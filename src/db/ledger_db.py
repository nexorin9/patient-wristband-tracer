"""异常事件台账数据库模块

实现异常事件台账数据库，支持持久化存储和查询
"""

import json
import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path


class LedgerDB:
    """异常事件台账数据库类

    支持异常记录的持久化存储和查询
    """

    def __init__(self, db_path: str = "data/ledger.db"):
        """初始化台账数据库

        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        # 确保目录存在
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        """初始化数据库和表结构"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 创建异常记录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anomaly_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT NOT NULL,
                rule_name TEXT NOT NULL,
                anomaly_events_json TEXT NOT NULL,
                severity TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 创建扫码事件表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scan_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                device_id TEXT,
                operator_id TEXT,
                location TEXT,
                notes TEXT,
                processed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 创建索引
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_anomaly_patient
            ON anomaly_records(patient_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_anomaly_severity
            ON anomaly_records(severity)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_anomaly_created
            ON anomaly_records(created_at)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_scan_patient
            ON scan_events(patient_id)
        """)

        conn.commit()
        conn.close()

    def save_anomaly(
        self,
        patient_id: str,
        rule_name: str,
        anomaly_events: List[Dict[str, Any]],
        severity: str,
        description: Optional[str] = None
    ) -> int:
        """保存异常记录

        Args:
            patient_id: 患者ID
            rule_name: 规则名称
            anomaly_events: 异常事件列表
            severity: 严重程度（INFO/WARNING/CRITICAL）
            description: 描述信息

        Returns:
            插入记录的ID
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO anomaly_records
            (patient_id, rule_name, anomaly_events_json, severity, description)
            VALUES (?, ?, ?, ?, ?)
        """, (
            patient_id,
            rule_name,
            json.dumps(anomaly_events, ensure_ascii=False),
            severity,
            description
        ))

        record_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return record_id if record_id is not None else 0

    def query_anomalies(
        self,
        patient_id: Optional[str] = None,
        severity: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """查询异常记录

        Args:
            patient_id: 患者ID（可选）
            severity: 严重程度（可选）
            start_date: 开始日期（可选）
            end_date: 结束日期（可选）
            limit: 返回记录数限制

        Returns:
            异常记录列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM anomaly_records WHERE 1=1"
        params: list[Any] = []

        if patient_id:
            query += " AND patient_id = ?"
            params.append(patient_id)

        if severity:
            query += " AND severity = ?"
            params.append(severity)

        if start_date:
            query += " AND created_at >= ?"
            params.append(start_date.isoformat())

        if end_date:
            query += " AND created_at <= ?"
            params.append(end_date.isoformat())

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            result = dict(row)
            result["anomaly_events"] = json.loads(result["anomaly_events_json"])
            del result["anomaly_events_json"]
            results.append(result)

        return results

    def get_summary_stats(self) -> Dict[str, Any]:
        """获取汇总统计

        Returns:
            汇总统计数据
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        # 总异常数
        cursor.execute("SELECT COUNT(*) as total FROM anomaly_records")
        total = cursor.fetchone()["total"]

        # 按严重程度统计
        cursor.execute("""
            SELECT severity, COUNT(*) as count
            FROM anomaly_records
            GROUP BY severity
        """)
        by_severity = {row["severity"]: row["count"] for row in cursor.fetchall()}

        # 按规则统计
        cursor.execute("""
            SELECT rule_name, COUNT(*) as count
            FROM anomaly_records
            GROUP BY rule_name
            ORDER BY count DESC
        """)
        by_rule = {row["rule_name"]: row["count"] for row in cursor.fetchall()}

        # 涉及患者数
        cursor.execute("SELECT COUNT(DISTINCT patient_id) as count FROM anomaly_records")
        unique_patients = cursor.fetchone()["count"]

        # 最近7天统计
        cursor.execute("""
            SELECT COUNT(*) as count FROM anomaly_records
            WHERE created_at >= datetime('now', '-7 days')
        """)
        last_7_days = cursor.fetchone()["count"]

        # 最近30天统计
        cursor.execute("""
            SELECT COUNT(*) as count FROM anomaly_records
            WHERE created_at >= datetime('now', '-30 days')
        """)
        last_30_days = cursor.fetchone()["count"]

        conn.close()

        return {
            "total_anomalies": total,
            "unique_patients": unique_patients,
            "by_severity": by_severity,
            "by_rule": by_rule,
            "last_7_days": last_7_days,
            "last_30_days": last_30_days
        }

    def save_scan_events(self, events: List[Dict[str, Any]]) -> int:
        """批量保存扫码事件

        Args:
            events: 扫码事件列表

        Returns:
            插入记录数
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        count = 0
        for event in events:
            timestamp = event.get("timestamp")
            if timestamp is None:
                timestamp = ""
            elif isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp).isoformat()
            elif hasattr(timestamp, "isoformat"):
                timestamp = timestamp.isoformat()

            cursor.execute("""
                INSERT INTO scan_events
                (patient_id, event_type, timestamp, device_id, operator_id, location, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                event.get("patient_id"),
                event.get("event_type"),
                timestamp,
                event.get("device_id"),
                event.get("operator_id"),
                event.get("location"),
                event.get("notes")
            ))
            count += 1

        conn.commit()
        conn.close()
        return count

    def get_patient_events(
        self,
        patient_id: str,
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        """获取指定患者的扫码事件

        Args:
            patient_id: 患者ID
            limit: 返回记录数限制

        Returns:
            扫码事件列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM scan_events
            WHERE patient_id = ?
            ORDER BY timestamp ASC
            LIMIT ?
        """, (patient_id, limit))

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    def mark_events_processed(self, patient_id: str) -> int:
        """标记指定患者的事件已处理

        Args:
            patient_id: 患者ID

        Returns:
            更新记录数
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE scan_events
            SET processed = 1
            WHERE patient_id = ? AND processed = 0
        """, (patient_id,))

        count = cursor.rowcount
        conn.commit()
        conn.close()
        return count