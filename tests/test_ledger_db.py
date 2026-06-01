"""SQLite台账数据库单元测试"""

import os
import sys
import tempfile
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.db.ledger_db import LedgerDB


class TestLedgerDB:
    """测试异常事件台账数据库"""

    @pytest.fixture
    def db(self):
        """创建临时数据库"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        db = LedgerDB(db_path)
        yield db

        # 清理
        os.unlink(db_path)

    def test_init_db(self, db):
        """测试数据库初始化"""
        # 验证表已创建
        conn = db._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name IN ('anomaly_records', 'scan_events')
        """)
        tables = [row["name"] for row in cursor.fetchall()]
        assert "anomaly_records" in tables
        assert "scan_events" in tables

        conn.close()

    def test_save_anomaly(self, db):
        """测试保存异常记录"""
        anomaly_events = [
            {"event_type": "billing", "timestamp": "2026-06-01T10:00:00"},
            {"event_type": "examination", "timestamp": "2026-06-01T10:05:00"}
        ]

        record_id = db.save_anomaly(
            patient_id="P001",
            rule_name="BillingBeforeExecutionRule",
            anomaly_events=anomaly_events,
            severity="CRITICAL",
            description="先计费后执行异常"
        )

        assert record_id > 0

        # 验证保存成功
        records = db.query_anomalies(patient_id="P001")
        assert len(records) == 1
        assert records[0]["patient_id"] == "P001"
        assert records[0]["rule_name"] == "BillingBeforeExecutionRule"
        assert records[0]["severity"] == "CRITICAL"

    def test_query_anomalies_by_patient(self, db):
        """测试按患者ID查询"""
        # 保存多个患者的异常
        db.save_anomaly("P001", "Rule1", [], "INFO", "test1")
        db.save_anomaly("P002", "Rule2", [], "WARNING", "test2")
        db.save_anomaly("P001", "Rule3", [], "CRITICAL", "test3")

        records = db.query_anomalies(patient_id="P001")
        assert len(records) == 2

    def test_query_anomalies_by_severity(self, db):
        """测试按严重程度查询"""
        db.save_anomaly("P001", "Rule1", [], "INFO")
        db.save_anomaly("P002", "Rule2", [], "WARNING")
        db.save_anomaly("P003", "Rule3", [], "CRITICAL")

        records = db.query_anomalies(severity="CRITICAL")
        assert len(records) == 1
        assert records[0]["patient_id"] == "P003"

    def test_query_anomalies_by_date_range(self, db):
        """测试按日期范围查询"""
        # 保存一些记录（时间戳由数据库自动生成）
        db.save_anomaly("P001", "Rule1", [], "INFO")
        db.save_anomaly("P002", "Rule2", [], "WARNING")

        # 查询最近30天
        records = db.query_anomalies(
            start_date=datetime.now() - timedelta(days=30)
        )
        assert len(records) >= 2

    def test_get_summary_stats(self, db):
        """测试获取汇总统计"""
        # 添加测试数据
        db.save_anomaly("P001", "Rule1", [], "INFO")
        db.save_anomaly("P002", "Rule1", [], "WARNING")
        db.save_anomaly("P003", "Rule2", [], "CRITICAL")
        db.save_anomaly("P004", "Rule2", [], "CRITICAL")

        stats = db.get_summary_stats()

        assert stats["total_anomalies"] == 4
        assert stats["unique_patients"] == 4
        assert stats["by_severity"]["INFO"] == 1
        assert stats["by_severity"]["WARNING"] == 1
        assert stats["by_severity"]["CRITICAL"] == 2
        assert stats["by_rule"]["Rule1"] == 2
        assert stats["by_rule"]["Rule2"] == 2

    def test_save_scan_events(self, db):
        """测试批量保存扫码事件"""
        events = [
            {
                "patient_id": "P001",
                "event_type": "admission",
                "timestamp": datetime.now(),
                "device_id": "DEV001",
                "operator_id": "OP001"
            },
            {
                "patient_id": "P001",
                "event_type": "examination",
                "timestamp": datetime.now(),
                "device_id": "DEV002",
                "operator_id": "OP002"
            }
        ]

        count = db.save_scan_events(events)
        assert count == 2

        # 验证保存成功
        patient_events = db.get_patient_events("P001")
        assert len(patient_events) == 2

    def test_get_patient_events(self, db):
        """测试获取患者事件"""
        events = [
            {
                "patient_id": "P001",
                "event_type": "admission",
                "timestamp": datetime(2026, 6, 1, 8, 0, 0)
            },
            {
                "patient_id": "P001",
                "event_type": "examination",
                "timestamp": datetime(2026, 6, 1, 9, 0, 0)
            },
            {
                "patient_id": "P001",
                "event_type": "medication",
                "timestamp": datetime(2026, 6, 1, 10, 0, 0)
            }
        ]

        db.save_scan_events(events)

        patient_events = db.get_patient_events("P001")
        assert len(patient_events) == 3
        # 验证按时间排序
        assert patient_events[0]["event_type"] == "admission"
        assert patient_events[1]["event_type"] == "examination"
        assert patient_events[2]["event_type"] == "medication"

    def test_mark_events_processed(self, db):
        """测试标记事件已处理"""
        events = [
            {
                "patient_id": "P001",
                "event_type": "admission",
                "timestamp": datetime.now()
            },
            {
                "patient_id": "P001",
                "event_type": "examination",
                "timestamp": datetime.now()
            }
        ]

        db.save_scan_events(events)

        # 标记前
        patient_events = db.get_patient_events("P001")
        assert all(e["processed"] == 0 for e in patient_events)

        # 标记后
        count = db.mark_events_processed("P001")
        assert count == 2

        patient_events = db.get_patient_events("P001")
        assert all(e["processed"] == 1 for e in patient_events)

    def test_empty_query(self, db):
        """测试空查询"""
        records = db.query_anomalies(patient_id="NONEXISTENT")
        assert len(records) == 0

        stats = db.get_summary_stats()
        assert stats["total_anomalies"] == 0
        assert stats["unique_patients"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])