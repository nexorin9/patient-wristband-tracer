"""扫码事件模拟器单元测试"""

import pytest
from datetime import datetime, timedelta
from pathlib import Path

from src.data.simulator import ScanEventSimulator, generate_sample_dataset
from src.data.scan_event import ScanEvent, EventType


class TestScanEventSimulator:
    """模拟器测试类"""

    def test_init(self):
        """测试模拟器初始化"""
        sim = ScanEventSimulator()
        assert len(sim.device_ids) == 20
        assert len(sim.operator_ids) == 20
        assert len(sim.locations) == 11

    def test_init_with_seed(self):
        """测试带随机种子的初始化"""
        sim1 = ScanEventSimulator(seed=42)
        sim2 = ScanEventSimulator(seed=42)

        # 相同种子应该生成相同结果
        events1 = sim1.generate_events_for_patient("P000001", datetime.now())
        events2 = sim2.generate_events_for_patient("P000001", datetime.now())

        assert len(events1) == len(events2)
        for e1, e2 in zip(events1, events2):
            assert e1.patient_id == e2.patient_id
            assert e1.event_type == e2.event_type

    def test_generate_patient_id(self):
        """测试患者ID生成"""
        sim = ScanEventSimulator()
        assert sim.generate_patient_id(1) == "P000001"
        assert sim.generate_patient_id(100) == "P000100"

    def test_generate_admission_time(self):
        """测试入院时间生成"""
        base = datetime(2024, 1, 1, 10, 0, 0)
        sim = ScanEventSimulator()
        admission = sim.generate_admission_time(base)

        # 应该在基准时间前后1小时内
        assert base - timedelta(hours=1) <= admission <= base + timedelta(hours=1)

    def test_generate_events_for_patient_normal(self):
        """测试正常场景事件生成"""
        sim = ScanEventSimulator(seed=42)
        patient_id = "P000001"
        admission_time = datetime(2024, 1, 1, 8, 0, 0)

        events = sim.generate_events_for_patient(patient_id, admission_time, include_anomaly=None)

        # 应该有5个事件：入院、检查、计费、发药、出院
        assert len(events) == 5

        event_types = [e.event_type for e in events]
        assert "admission" in event_types
        assert "examination" in event_types
        assert "billing" in event_types
        assert "medication" in event_types
        assert "discharge" in event_types

        # 验证时间顺序
        for i in range(len(events) - 1):
            assert events[i].timestamp <= events[i + 1].timestamp

    def test_generate_events_for_patient_billing_before_exec(self):
        """测试先计费后执行异常"""
        sim = ScanEventSimulator(seed=42)
        patient_id = "P000001"
        admission_time = datetime(2024, 1, 1, 8, 0, 0)

        events = sim.generate_events_for_patient(
            patient_id, admission_time, include_anomaly="billing_before_exec"
        )

        # 找到计费和检查事件
        billing_event = next(e for e in events if e.event_type == "billing")
        exam_event = next(e for e in events if e.event_type == "examination")

        # 计费时间应该早于检查时间
        assert billing_event.timestamp < exam_event.timestamp

    def test_generate_events_for_patient_missing_exam(self):
        """测试检查缺失异常"""
        sim = ScanEventSimulator(seed=42)
        patient_id = "P000001"
        admission_time = datetime(2024, 1, 1, 8, 0, 0)

        events = sim.generate_events_for_patient(
            patient_id, admission_time, include_anomaly="missing_exam"
        )

        # 应该没有检查事件
        event_types = [e.event_type for e in events]
        assert "examination" not in event_types

    def test_generate_events_for_patient_sequence_error(self):
        """测试事件顺序错乱异常"""
        sim = ScanEventSimulator(seed=42)
        patient_id = "P000001"
        admission_time = datetime(2024, 1, 1, 8, 0, 0)

        events = sim.generate_events_for_patient(
            patient_id, admission_time, include_anomaly="sequence_error"
        )

        # 找到发药和检查事件
        exam_event = next(e for e in events if e.event_type == "examination")
        med_event = next(e for e in events if e.event_type == "medication")

        # 由于顺序错乱，检查时间应该晚于发药时间
        assert exam_event.timestamp > med_event.timestamp

    def test_generate_dataset_normal(self):
        """测试生成正常数据集"""
        sim = ScanEventSimulator(seed=42)
        base_time = datetime(2024, 1, 1, 8, 0, 0)

        events = sim.generate_dataset(
            num_patients=50,
            start_time=base_time,
            anomaly_ratio=0
        )

        # 50名患者 * 5事件 = 250条
        assert len(events) == 250

    def test_generate_dataset_with_anomalies(self):
        """测试生成带异常的数据集"""
        sim = ScanEventSimulator(seed=42)
        base_time = datetime(2024, 1, 1, 8, 0, 0)

        events = sim.generate_dataset(
            num_patients=30,
            start_time=base_time,
            anomaly_ratio=0.5
        )

        # 30名患者，由于missing_exam减少事件数，总数应该 < 150
        # 至少应该有30*4=120条（missing_exam情况）
        assert len(events) >= 120
        assert len(events) <= 150  # 正常情况不超过150

    def test_export_to_csv(self, tmp_path):
        """测试CSV导出"""
        sim = ScanEventSimulator(seed=42)
        events = sim.generate_dataset(num_patients=10, start_time=datetime.now(), anomaly_ratio=0)

        output_path = tmp_path / "test_events.csv"
        sim.export_to_csv(events, output_path)

        assert output_path.exists()

        # 验证CSV内容
        import csv
        with open(output_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == len(events)

        # 验证列名
        assert "patient_id" in rows[0]
        assert "event_type" in rows[0]
        assert "timestamp" in rows[0]


class TestGenerateSampleDataset:
    """示例数据生成测试"""

    def test_generate_sample_dataset_normal(self, tmp_path):
        """测试生成正常示例数据"""
        output_path = generate_sample_dataset(tmp_path, "normal")
        assert output_path.exists()
        assert output_path.name == "sample_normal.csv"

    def test_generate_sample_dataset_billing_missing(self, tmp_path):
        """测试生成计费异常示例数据"""
        output_path = generate_sample_dataset(tmp_path, "billing_missing")
        assert output_path.exists()
        assert output_path.name == "sample_anomaly_billing.csv"

    def test_generate_sample_dataset_sequence(self, tmp_path):
        """测试生成顺序异常示例数据"""
        output_path = generate_sample_dataset(tmp_path, "sequence")
        assert output_path.exists()
        assert output_path.name == "sample_anomaly_sequence.csv"

    def test_generate_sample_dataset_large(self, tmp_path):
        """测试生成大数据集"""
        output_path = generate_sample_dataset(tmp_path, "large")
        assert output_path.exists()
        assert output_path.name == "sample_large.csv"

    def test_generate_sample_dataset_invalid_type(self, tmp_path):
        """测试无效的数据集类型"""
        with pytest.raises(ValueError):
            generate_sample_dataset(tmp_path, "invalid_type")


class TestScanEvent:
    """ScanEvent数据类测试"""

    def test_scan_event_to_dict(self):
        """测试事件转字典"""
        event = ScanEvent(
            patient_id="P000001",
            event_type="admission",
            timestamp=datetime(2024, 1, 1, 8, 0, 0),
            device_id="D001",
            operator_id="N1001"
        )

        d = event.to_dict()
        assert d["patient_id"] == "P000001"
        assert d["event_type"] == "admission"
        assert d["timestamp"] == "2024-01-01T08:00:00"

    def test_scan_event_from_dict(self):
        """测试从字典创建事件"""
        data = {
            "patient_id": "P000001",
            "event_type": "admission",
            "timestamp": "2024-01-01T08:00:00",
            "device_id": "D001",
            "operator_id": "N1001"
        }

        event = ScanEvent.from_dict(data)
        assert event.patient_id == "P000001"
        assert event.timestamp == datetime(2024, 1, 1, 8, 0, 0)

    def test_scan_event_invalid_type(self):
        """测试无效事件类型"""
        with pytest.raises(ValueError):
            ScanEvent(
                patient_id="P000001",
                event_type="invalid_type",
                timestamp=datetime.now()
            )