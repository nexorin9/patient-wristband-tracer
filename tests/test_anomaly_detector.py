"""异常检测规则引擎测试"""

import pytest
from datetime import datetime, timedelta
from src.data.scan_event import ScanEvent, EventType
from src.rules.anomaly_detector import (
    AnomalyDetector,
    BillingBeforeExecutionRule,
    MissingExaminationRule,
    TimeSequenceRule,
    EventOrderRule,
    DuplicateEventRule,
    GapDetectionRule,
    RuleResult,
    Severity,
    create_default_detector,
)


class TestBillingBeforeExecutionRule:
    """测试先计费后执行规则"""

    def test_normal_order(self):
        """正常顺序：先检查后计费"""
        rule = BillingBeforeExecutionRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(
                patient_id="P001",
                event_type=EventType.ADMISSION.value,
                timestamp=base_time,
            ),
            ScanEvent(
                patient_id="P001",
                event_type=EventType.EXAMINATION.value,
                timestamp=base_time + timedelta(hours=1),
            ),
            ScanEvent(
                patient_id="P001",
                event_type=EventType.BILLING.value,
                timestamp=base_time + timedelta(hours=2),
            ),
        ]

        results = rule.detect(events)
        assert len(results) == 0  # 无异常

    def test_billing_before_execution(self):
        """异常：先计费后检查"""
        rule = BillingBeforeExecutionRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(
                patient_id="P001",
                event_type=EventType.ADMISSION.value,
                timestamp=base_time,
            ),
            ScanEvent(
                patient_id="P001",
                event_type=EventType.BILLING.value,
                timestamp=base_time + timedelta(hours=1),
            ),
            ScanEvent(
                patient_id="P001",
                event_type=EventType.EXAMINATION.value,
                timestamp=base_time + timedelta(hours=2),
            ),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].rule_name == "BillingBeforeExecution"
        assert results[0].severity == Severity.WARNING
        assert "先计费后执行" in results[0].description

    def test_multiple_patients(self):
        """多患者场景"""
        rule = BillingBeforeExecutionRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            # 患者1：正常顺序
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.BILLING.value, timestamp=base_time + timedelta(hours=2)),
            # 患者2：异常顺序
            ScanEvent(patient_id="P002", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P002", event_type=EventType.BILLING.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P002", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].patient_id == "P002"


class TestMissingExaminationRule:
    """测试检查缺失规则"""

    def test_normal_examination_complete(self):
        """正常：检查完成"""
        rule = MissingExaminationRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.MEDICATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 0

    def test_missing_examination(self):
        """异常：发药时检查未完成"""
        rule = MissingExaminationRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            # 没有检查事件，只有计费
            ScanEvent(patient_id="P001", event_type=EventType.BILLING.value, timestamp=base_time + timedelta(hours=1), notes="检查费"),
            ScanEvent(patient_id="P001", event_type=EventType.MEDICATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].rule_name == "MissingExamination"
        assert results[0].severity == Severity.CRITICAL


class TestTimeSequenceRule:
    """测试时间序矛盾规则"""

    def test_normal_sequence(self):
        """正常顺序"""
        rule = TimeSequenceRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.DISCHARGE.value, timestamp=base_time + timedelta(days=1)),
        ]

        results = rule.detect(events)
        assert len(results) == 0

    def test_discharge_before_admission(self):
        """异常：出院在入院之前"""
        rule = TimeSequenceRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.DISCHARGE.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time + timedelta(hours=1)),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].rule_name == "TimeSequenceViolation"
        assert results[0].severity == Severity.CRITICAL


class TestAnomalyDetector:
    """测试异常检测器"""

    def test_add_remove_rules(self):
        """测试规则添加和移除"""
        detector = AnomalyDetector()

        rule = BillingBeforeExecutionRule()
        detector.add_rule(rule)

        assert "BillingBeforeExecution" in detector.get_rules()

        detector.remove_rule("BillingBeforeExecution")
        assert "BillingBeforeExecution" not in detector.get_rules()

    def test_run_all_rules(self):
        """测试执行所有规则"""
        detector = create_default_detector()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            # 异常1：先计费后执行
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.BILLING.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=2)),
            # 异常2：时间序矛盾
            ScanEvent(patient_id="P002", event_type=EventType.DISCHARGE.value, timestamp=base_time),
            ScanEvent(patient_id="P002", event_type=EventType.ADMISSION.value, timestamp=base_time + timedelta(hours=1)),
        ]

        results = detector.run_all_rules(events)
        assert len(results) >= 2
        rule_names = [r.rule_name for r in results]
        assert "BillingBeforeExecution" in rule_names
        assert "TimeSequenceViolation" in rule_names

    def test_empty_events(self):
        """空事件列表"""
        detector = create_default_detector()
        results = detector.run_all_rules([])
        assert len(results) == 0


class TestRuleResult:
    """测试规则结果数据类"""

    def test_to_dict(self):
        """测试序列化"""
        result = RuleResult(
            patient_id="P001",
            rule_name="TestRule",
            anomaly_events=[
                ScanEvent(
                    patient_id="P001",
                    event_type=EventType.ADMISSION.value,
                    timestamp=datetime(2024, 1, 1, 10, 0, 0),
                )
            ],
            severity=Severity.WARNING,
            description="Test description",
            details={"key": "value"},
        )

        d = result.to_dict()
        assert d["patient_id"] == "P001"
        assert d["rule_name"] == "TestRule"
        assert d["severity"] == "warning"
        assert len(d["anomaly_events"]) == 1
        assert d["details"]["key"] == "value"


class TestCreateDefaultDetector:
    """测试默认检测器创建"""

    def test_has_all_basic_rules(self):
        """默认检测器包含所有基础规则"""
        detector = create_default_detector()

        rules = detector.get_rules()
        assert "BillingBeforeExecution" in rules
        assert "MissingExamination" in rules
        assert "TimeSequenceViolation" in rules
        assert "EventOrderViolation" in rules
        assert "DuplicateEvent" in rules
        assert "EventGap" in rules

    def test_detect_multiple_anomalies(self):
        """检测多种异常"""
        detector = create_default_detector()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            # 先计费后执行
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.BILLING.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=2)),
            # 时间序矛盾
            ScanEvent(patient_id="P002", event_type=EventType.DISCHARGE.value, timestamp=base_time),
            ScanEvent(patient_id="P002", event_type=EventType.ADMISSION.value, timestamp=base_time + timedelta(hours=1)),
        ]

        results = detector.detect(events)
        assert len(results) >= 2


class TestEventOrderRule:
    """测试事件顺序异常规则"""

    def test_normal_order(self):
        """正常顺序"""
        rule = EventOrderRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.MEDICATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 0

    def test_medication_before_examination(self):
        """异常：发药在检查之前"""
        rule = EventOrderRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.MEDICATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].rule_name == "EventOrderViolation"
        assert results[0].severity == Severity.WARNING

    def test_discharge_before_medication(self):
        """异常：出院在发药之前"""
        rule = EventOrderRule()

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.DISCHARGE.value, timestamp=base_time + timedelta(hours=2)),
            ScanEvent(patient_id="P001", event_type=EventType.MEDICATION.value, timestamp=base_time + timedelta(hours=3)),
        ]

        results = rule.detect(events)
        assert len(results) >= 1
        assert any(r.rule_name == "EventOrderViolation" for r in results)


class TestDuplicateEventRule:
    """测试重复事件检测规则"""

    def test_no_duplicate(self):
        """正常：无重复"""
        rule = DuplicateEventRule(min_interval_minutes=10)

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=1)),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 0

    def test_duplicate_examination(self):
        """异常：重复检查"""
        rule = DuplicateEventRule(min_interval_minutes=10)

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(minutes=5)),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(minutes=8)),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].rule_name == "DuplicateEvent"
        assert results[0].severity == Severity.INFO


class TestGapDetectionRule:
    """测试事件间隔异常规则"""

    def test_normal_gap(self):
        """正常：间隔正常"""
        rule = GapDetectionRule(max_gap_hours=24)

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=2)),
        ]

        results = rule.detect(events)
        assert len(results) == 0

    def test_long_gap(self):
        """异常：入院后超过24小时无操作"""
        rule = GapDetectionRule(max_gap_hours=24)

        base_time = datetime(2024, 1, 1, 10, 0, 0)
        events = [
            ScanEvent(patient_id="P001", event_type=EventType.ADMISSION.value, timestamp=base_time),
            ScanEvent(patient_id="P001", event_type=EventType.EXAMINATION.value, timestamp=base_time + timedelta(hours=25)),
        ]

        results = rule.detect(events)
        assert len(results) == 1
        assert results[0].rule_name == "EventGap"
        assert results[0].severity == Severity.WARNING