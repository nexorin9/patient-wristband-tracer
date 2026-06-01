"""扫码事件解析器单元测试"""

import pytest
import json
from datetime import datetime, timedelta
from pathlib import Path

from src.data.parser import ScanEventParser, ValidationError
from src.data.scan_event import ScanEvent


class TestScanEventParser:
    """解析器测试类"""

    @pytest.fixture
    def parser(self):
        """创建解析器实例"""
        return ScanEventParser()

    @pytest.fixture
    def strict_parser(self):
        """创建严格模式解析器"""
        return ScanEventParser(strict=True)

    @pytest.fixture
    def sample_csv_content(self):
        """示例 CSV 内容"""
        return """patient_id,event_type,timestamp,device_id,operator_id,location,notes
P000001,admission,2024-01-01T08:00:00,D001,N1001,入院登记处,正常入院
P000001,examination,2024-01-01T10:30:00,D005,N1002,检验科,
P000001,billing,2024-01-01T11:00:00,D010,N1003,收费处,
P000001,medication,2024-01-01T11:30:00,D015,N1004,药房,
P000001,discharge,2024-01-01T15:00:00,D020,N1005,出院结算处,"""

    @pytest.fixture
    def sample_json_content(self):
        """示例 JSON 内容"""
        return [
            {
                "patient_id": "P000001",
                "event_type": "admission",
                "timestamp": "2024-01-01T08:00:00",
                "device_id": "D001",
                "operator_id": "N1001",
                "location": "入院登记处"
            },
            {
                "patient_id": "P000001",
                "event_type": "examination",
                "timestamp": "2024-01-01T10:30:00",
                "device_id": "D005",
                "operator_id": "N1002",
                "location": "检验科"
            }
        ]

    def test_init(self, parser):
        """测试解析器初始化"""
        assert parser.strict is False
        assert parser.errors == []

    def test_init_strict(self, strict_parser):
        """测试严格模式初始化"""
        assert strict_parser.strict is True

    def test_from_csv_string_io(self, parser, sample_csv_content, tmp_path):
        """测试从 CSV 字符串解析"""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(sample_csv_content, encoding="utf-8")

        events = parser.from_csv(csv_file)

        assert len(events) == 5
        assert events[0].patient_id == "P000001"
        assert events[0].event_type == "admission"
        assert events[0].timestamp == datetime(2024, 1, 1, 8, 0, 0)

    def test_from_csv_file_not_found(self, parser):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            parser.from_csv(Path("/nonexistent/file.csv"))

    def test_from_csv_empty_file(self, parser, tmp_path):
        """测试空文件"""
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("", encoding="utf-8")

        events = parser.from_csv(csv_file)
        assert len(events) == 0

    def test_from_csv_missing_optional_columns(self, parser, tmp_path):
        """测试缺少可选列（应正常解析）"""
        csv_file = tmp_path / "missing_optional.csv"
        csv_file.write_text("patient_id,event_type,timestamp\nP000001,admission,2024-01-01T08:00:00", encoding="utf-8")

        events = parser.from_csv(csv_file)
        assert len(events) == 1
        assert events[0].patient_id == "P000001"
        assert events[0].device_id is None  # 缺失的可选列

    def test_from_json_string_io(self, parser, sample_json_content, tmp_path):
        """测试从 JSON 解析"""
        json_file = tmp_path / "test.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(sample_json_content, f)

        events = parser.from_json(json_file)

        assert len(events) == 2
        assert events[0].patient_id == "P000001"
        assert events[0].event_type == "admission"
        assert events[1].event_type == "examination"

    def test_from_json_nested_format(self, parser, tmp_path):
        """测试嵌套 JSON 格式"""
        data = {
            "events": [
                {
                    "patient_id": "P000001",
                    "event_type": "admission",
                    "timestamp": "2024-01-01T08:00:00"
                }
            ]
        }
        json_file = tmp_path / "nested.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(data, f)

        events = parser.from_json(json_file)
        assert len(events) == 1

    def test_from_json_empty_array(self, parser, tmp_path):
        """测试空数组"""
        json_file = tmp_path / "empty.json"
        json_file.write_text("[]", encoding="utf-8")

        events = parser.from_json(json_file)
        assert len(events) == 0

    def test_validate_events_valid(self, parser):
        """测试验证有效事件"""
        events = [
            ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0)),
            ScanEvent("P000001", "examination", datetime(2024, 1, 1, 10, 0, 0)),
        ]

        result = parser.validate_events(events)

        assert result["total"] == 2
        assert result["valid"] == 2
        assert result["invalid"] == 0
        assert result["patient_count"] == 1
        assert "admission" in result["by_type"]
        assert result["time_range"]["min"] == datetime(2024, 1, 1, 8, 0, 0)

    def test_validate_events_with_errors(self, parser):
        """测试验证有错误的事件"""
        # 创建事件后手动设置无效类型来测试验证逻辑
        event1 = ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0))
        event2 = ScanEvent("P000002", "examination", datetime(2024, 1, 1, 10, 0, 0))
        event2.patient_id = ""  # 空患者ID
        event3 = ScanEvent("P000003", "admission", datetime(2024, 1, 1, 12, 0, 0))
        # 手动设置无效事件类型
        object.__setattr__(event3, "event_type", "invalid_type")

        events = [event1, event2, event3]

        result = parser.validate_events(events)

        assert result["total"] == 3
        assert result["valid"] == 1
        assert result["invalid"] == 2
        assert len(result["errors"]) == 2

    def test_validate_events_empty(self, parser):
        """测试验证空列表"""
        result = parser.validate_events([])
        assert result["total"] == 0
        assert result["valid"] == 0
        assert result["invalid"] == 0

    def test_filter_by_patient(self, parser):
        """测试按患者ID筛选"""
        events = [
            ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0)),
            ScanEvent("P000001", "examination", datetime(2024, 1, 1, 10, 0, 0)),
            ScanEvent("P000002", "admission", datetime(2024, 1, 1, 9, 0, 0)),
        ]

        filtered = parser.filter_by_patient(events, "P000001")

        assert len(filtered) == 2
        assert all(e.patient_id == "P000001" for e in filtered)

    def test_filter_by_timerange(self, parser):
        """测试按时间范围筛选"""
        events = [
            ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0)),
            ScanEvent("P000001", "examination", datetime(2024, 1, 1, 10, 0, 0)),
            ScanEvent("P000001", "discharge", datetime(2024, 1, 1, 15, 0, 0)),
        ]

        # 筛选 9点到12点之间
        filtered = parser.filter_by_timerange(
            events,
            start_time=datetime(2024, 1, 1, 9, 0, 0),
            end_time=datetime(2024, 1, 1, 12, 0, 0)
        )

        assert len(filtered) == 1
        assert filtered[0].event_type == "examination"

    def test_filter_by_timerange_start_only(self, parser):
        """测试仅指定开始时间"""
        events = [
            ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0)),
            ScanEvent("P000001", "discharge", datetime(2024, 1, 1, 15, 0, 0)),
        ]

        filtered = parser.filter_by_timerange(
            events,
            start_time=datetime(2024, 1, 1, 10, 0, 0)
        )

        assert len(filtered) == 1
        assert filtered[0].event_type == "discharge"

    def test_filter_by_event_types(self, parser):
        """测试按事件类型筛选"""
        events = [
            ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0)),
            ScanEvent("P000001", "examination", datetime(2024, 1, 1, 10, 0, 0)),
            ScanEvent("P000001", "billing", datetime(2024, 1, 1, 10, 30, 0)),
            ScanEvent("P000001", "medication", datetime(2024, 1, 1, 11, 0, 0)),
        ]

        filtered = parser.filter_by_event_types(events, ["admission", "discharge"])

        assert len(filtered) == 1
        assert filtered[0].event_type == "admission"

    def test_parse_timestamp_formats(self, parser):
        """测试多种时间戳格式解析"""
        test_cases = [
            ("2024-01-01T08:00:00", datetime(2024, 1, 1, 8, 0, 0)),
            ("2024-01-01 08:00:00", datetime(2024, 1, 1, 8, 0, 0)),
            ("2024/01/01 08:00:00", datetime(2024, 1, 1, 8, 0, 0)),
            ("2024-01-01", datetime(2024, 1, 1, 0, 0, 0)),
        ]

        for ts_str, expected in test_cases:
            result = parser._parse_timestamp(ts_str)
            assert result == expected, f"Failed for {ts_str}"

    def test_parse_timestamp_invalid(self, parser):
        """测试无效时间戳"""
        with pytest.raises(ValueError, match="无法解析时间戳"):
            parser._parse_timestamp("invalid-timestamp")

    def test_strict_mode_raises_error(self, strict_parser, tmp_path):
        """测试严格模式遇到错误时抛异常"""
        csv_file = tmp_path / "invalid.csv"
        csv_file.write_text(
            "patient_id,event_type,timestamp\nP000001,admission,invalid-time",
            encoding="utf-8"
        )

        with pytest.raises(ValidationError):
            strict_parser.from_csv(csv_file)


class TestScanEventParserIntegration:
    """解析器集成测试"""

    def test_csv_roundtrip(self, tmp_path):
        """测试 CSV 解析后导出"""
        from src.data.simulator import ScanEventSimulator

        # 生成数据
        sim = ScanEventSimulator(seed=42)
        events = sim.generate_dataset(num_patients=5, start_time=datetime.now(), anomaly_ratio=0)

        # 导出 CSV
        csv_path = tmp_path / "roundtrip.csv"
        sim.export_to_csv(events, csv_path)

        # 重新解析
        parser = ScanEventParser()
        parsed_events = parser.from_csv(csv_path)

        assert len(parsed_events) == len(events)
        assert parsed_events[0].patient_id == events[0].patient_id

    def test_json_roundtrip(self, tmp_path):
        """测试 JSON 解析后导出"""
        events = [
            ScanEvent("P000001", "admission", datetime(2024, 1, 1, 8, 0, 0)),
            ScanEvent("P000001", "examination", datetime(2024, 1, 1, 10, 0, 0)),
        ]

        # 导出 JSON
        json_path = tmp_path / "roundtrip.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump([e.to_dict() for e in events], f)

        # 重新解析
        parser = ScanEventParser()
        parsed_events = parser.from_json(json_path)

        assert len(parsed_events) == len(events)
        assert parsed_events[0].patient_id == events[0].patient_id