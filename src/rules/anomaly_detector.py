"""异常检测规则引擎

检测先计费后执行、检查缺失、时间序矛盾等异常
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Dict, Any

from src.data.scan_event import ScanEvent, EventType


class Severity(Enum):
    """异常严重程度"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class RuleResult:
    """规则检测结果"""
    patient_id: str
    rule_name: str
    anomaly_events: List[ScanEvent]
    severity: Severity
    description: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "patient_id": self.patient_id,
            "rule_name": self.rule_name,
            "anomaly_events": [
                {
                    "event_type": e.event_type,
                    "timestamp": e.timestamp.isoformat() if isinstance(e.timestamp, datetime) else str(e.timestamp),
                    "device_id": e.device_id,
                    "operator_id": e.operator_id,
                }
                for e in self.anomaly_events
            ],
            "severity": self.severity.value,
            "description": self.description,
            "details": self.details,
        }


class Rule(ABC):
    """规则基类"""

    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description

    @abstractmethod
    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        """检测异常

        Args:
            events: 事件列表

        Returns:
            异常结果列表
        """
        pass


class BillingBeforeExecutionRule(Rule):
    """先计费后执行规则

    检测检查事件在计费记录之后发生的情况（异常：应该先执行检查再计费）
    """

    def __init__(self):
        super().__init__(
            name="BillingBeforeExecution",
            description="检测先计费后执行的异常"
        )

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        results = []

        # 按患者分组
        patient_events: Dict[str, List[ScanEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        for patient_id, patient_events_list in patient_events.items():
            # 按时间排序
            sorted_events = sorted(patient_events_list, key=lambda e: e.timestamp)

            billing_events = [e for e in sorted_events if e.event_type == EventType.BILLING.value]
            examination_events = [e for e in sorted_events if e.event_type == EventType.EXAMINATION.value]

            # 检查每个计费事件是否在对应检查之前
            for billing in billing_events:
                for exam in examination_events:
                    # 如果计费时间晚于检查时间（计费在检查之后，正常）
                    if billing.timestamp >= exam.timestamp:
                        continue

                    # 计费在检查之前，这是异常
                    results.append(RuleResult(
                        patient_id=patient_id,
                        rule_name=self.name,
                        anomaly_events=[billing, exam],
                        severity=Severity.WARNING,
                        description=f"患者 {patient_id} 存在先计费后执行异常：计费时间 {billing.timestamp} 早于检查时间 {exam.timestamp}",
                        details={
                            "billing_time": billing.timestamp.isoformat() if isinstance(billing.timestamp, datetime) else str(billing.timestamp),
                            "examination_time": exam.timestamp.isoformat() if isinstance(exam.timestamp, datetime) else str(exam.timestamp),
                        }
                    ))

        return results


class MissingExaminationRule(Rule):
    """检查缺失规则

    检测发药或出院时有未完成的检查（如有检查计费但未执行检查）
    """

    def __init__(self):
        super().__init__(
            name="MissingExamination",
            description="检测检查缺失异常"
        )

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        results = []

        # 按患者分组
        patient_events: Dict[str, List[ScanEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        for patient_id, patient_events_list in patient_events.items():
            sorted_events = sorted(patient_events_list, key=lambda e: e.timestamp)

            # 获取所有检查相关的计费事件
            billing_exams = [e for e in sorted_events if e.event_type == EventType.BILLING.value and "检查" in (e.notes or "")]
            exam_events = [e for e in sorted_events if e.event_type == EventType.EXAMINATION.value]

            # 发药和出院事件
            medication_events = [e for e in sorted_events if e.event_type == EventType.MEDICATION.value]
            discharge_events = [e for e in sorted_events if e.event_type == EventType.DISCHARGE.value]

            # 如果有发药或出院事件，但检查未完成
            if (medication_events or discharge_events) and not exam_events:
                # 检查是否有检查计费但没有实际检查
                if billing_exams:
                    results.append(RuleResult(
                        patient_id=patient_id,
                        rule_name=self.name,
                        anomaly_events=billing_exams,
                        severity=Severity.CRITICAL,
                        description=f"患者 {patient_id} 存在检查缺失异常：已计费但未执行检查",
                        details={
                            "billing_exam_count": len(billing_exams),
                            "exam_executed_count": len(exam_events),
                        }
                    ))

        return results


class TimeSequenceRule(Rule):
    """时间序矛盾规则

    检测时间序矛盾（如出院在入院之前）
    """

    def __init__(self):
        super().__init__(
            name="TimeSequenceViolation",
            description="检测时间序矛盾异常"
        )

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        results = []

        # 按患者分组
        patient_events: Dict[str, List[ScanEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        for patient_id, patient_events_list in patient_events.items():
            sorted_events = sorted(patient_events_list, key=lambda e: e.timestamp)

            # 找入院和出院事件
            admission_events = [e for e in sorted_events if e.event_type == EventType.ADMISSION.value]
            discharge_events = [e for e in sorted_events if e.event_type == EventType.DISCHARGE.value]

            if not admission_events or not discharge_events:
                continue

            earliest_admission = admission_events[0]
            latest_discharge = discharge_events[-1]

            # 出院在入院之前（异常）
            if latest_discharge.timestamp < earliest_admission.timestamp:
                results.append(RuleResult(
                    patient_id=patient_id,
                    rule_name=self.name,
                    anomaly_events=[earliest_admission, latest_discharge],
                    severity=Severity.CRITICAL,
                    description=f"患者 {patient_id} 存在时间序矛盾：出院时间 {latest_discharge.timestamp} 早于入院时间 {earliest_admission.timestamp}",
                    details={
                        "admission_time": earliest_admission.timestamp.isoformat() if isinstance(earliest_admission.timestamp, datetime) else str(earliest_admission.timestamp),
                        "discharge_time": latest_discharge.timestamp.isoformat() if isinstance(latest_discharge.timestamp, datetime) else str(latest_discharge.timestamp),
                    }
                ))

        return results


class EventOrderRule(Rule):
    """事件顺序异常规则

    检测不合逻辑的事件顺序（如发药在入院之前）
    """

    # 定义合法的事件顺序：后面的事件类型不能在前面的事件类型之前发生
    VALID_ORDER = {
        EventType.ADMISSION.value: [EventType.EXAMINATION.value, EventType.MEDICATION.value, EventType.BILLING.value, EventType.DISCHARGE.value],
        EventType.EXAMINATION.value: [EventType.MEDICATION.value, EventType.BILLING.value, EventType.DISCHARGE.value],
        EventType.MEDICATION.value: [EventType.BILLING.value, EventType.DISCHARGE.value],
        EventType.BILLING.value: [EventType.DISCHARGE.value],
    }

    def __init__(self):
        super().__init__(
            name="EventOrderViolation",
            description="检测事件顺序异常"
        )

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        results = []

        # 按患者分组
        patient_events: Dict[str, List[ScanEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        for patient_id, patient_events_list in patient_events.items():
            sorted_events = sorted(patient_events_list, key=lambda e: e.timestamp)

            # 检查每个事件是否在合法位置
            for i, event in enumerate(sorted_events):
                event_type = event.event_type
                if event_type not in self.VALID_ORDER:
                    continue

                allowed_types = set(self.VALID_ORDER[event_type])

                # 检查之前发生的事件类型是否有不允许的
                for j in range(i):
                    prev_event_type = sorted_events[j].event_type
                    # 如果之前的类型是当前事件之前不应该发生的
                    if prev_event_type in allowed_types:
                        # 这个检查其实不对，因为 VALID_ORDER 是指"在这个事件之后可以发生什么"
                        # 实际上我们应该检查"在这个事件之前不应该发生什么"
                        pass

                # 检查当前事件是否在不允许它的前置事件之后发生
                for prev_type in allowed_types:
                    # 如果前置事件不应该出现在当前事件之前，则跳过
                    pass

            # 更简单的逻辑：检查非法顺序对
            for i in range(len(sorted_events)):
                for j in range(i + 1, len(sorted_events)):
                    earlier_event = sorted_events[i]
                    later_event = sorted_events[j]
                    earlier_type = earlier_event.event_type
                    later_type = later_event.event_type

                    # 如果later_type不应该在earlier_type之后发生
                    if later_type in self.VALID_ORDER and earlier_type in self.VALID_ORDER[later_type]:
                        results.append(RuleResult(
                            patient_id=patient_id,
                            rule_name=self.name,
                            anomaly_events=[earlier_event, later_event],
                            severity=Severity.WARNING,
                            description=f"患者 {patient_id} 存在事件顺序异常：{later_type} 事件发生在 {earlier_type} 事件之前",
                            details={
                                "earlier_event": earlier_event.event_type,
                                "later_event": later_event.event_type,
                                "earlier_time": earlier_event.timestamp.isoformat() if isinstance(earlier_event.timestamp, datetime) else str(earlier_event.timestamp),
                                "later_time": later_event.timestamp.isoformat() if isinstance(later_event.timestamp, datetime) else str(later_event.timestamp),
                            }
                        ))

        return results


class DuplicateEventRule(Rule):
    """重复事件检测规则

    检测同一检查在短时间内多次（如同一检查在10分钟内重复）
    """

    def __init__(self, min_interval_minutes: int = 10):
        super().__init__(
            name="DuplicateEvent",
            description="检测重复事件异常"
        )
        self.min_interval_minutes = min_interval_minutes

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        results = []

        # 按患者分组
        patient_events: Dict[str, List[ScanEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        for patient_id, patient_events_list in patient_events.items():
            sorted_events = sorted(patient_events_list, key=lambda e: e.timestamp)

            # 按事件类型分组检测重复
            from collections import defaultdict
            events_by_type: Dict[str, List[ScanEvent]] = defaultdict(list)
            for event in sorted_events:
                events_by_type[event.event_type].append(event)

            for event_type, type_events in events_by_type.items():
                for i in range(len(type_events)):
                    for j in range(i + 1, len(type_events)):
                        time_diff = (type_events[j].timestamp - type_events[i].timestamp).total_seconds() / 60
                        if time_diff <= self.min_interval_minutes:
                            results.append(RuleResult(
                                patient_id=patient_id,
                                rule_name=self.name,
                                anomaly_events=[type_events[i], type_events[j]],
                                severity=Severity.INFO,
                                description=f"患者 {patient_id} 存在重复{event_type}事件：两次事件间隔 {time_diff:.1f} 分钟",
                                details={
                                    "event_type": event_type,
                                    "first_time": type_events[i].timestamp.isoformat() if isinstance(type_events[i].timestamp, datetime) else str(type_events[i].timestamp),
                                    "second_time": type_events[j].timestamp.isoformat() if isinstance(type_events[j].timestamp, datetime) else str(type_events[j].timestamp),
                                    "interval_minutes": time_diff,
                                }
                            ))

        return results


class GapDetectionRule(Rule):
    """事件间隔异常规则

    检测事件间隔异常（如入院后超过指定小时数未做任何检查）
    """

    def __init__(self, max_gap_hours: int = 24):
        super().__init__(
            name="EventGap",
            description="检测事件间隔异常"
        )
        self.max_gap_hours = max_gap_hours

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        results = []

        # 按患者分组
        patient_events: Dict[str, List[ScanEvent]] = {}
        for event in events:
            if event.patient_id not in patient_events:
                patient_events[event.patient_id] = []
            patient_events[event.patient_id].append(event)

        for patient_id, patient_events_list in patient_events.items():
            sorted_events = sorted(patient_events_list, key=lambda e: e.timestamp)

            # 找入院事件
            admission_events = [e for e in sorted_events if e.event_type == EventType.ADMISSION.value]
            if not admission_events:
                continue

            first_admission = admission_events[0]

            # 检查入院后第一个非入院事件的时间间隔
            for event in sorted_events:
                if event.event_type == EventType.ADMISSION.value:
                    continue

                gap_hours = (event.timestamp - first_admission.timestamp).total_seconds() / 3600

                if gap_hours > self.max_gap_hours:
                    results.append(RuleResult(
                        patient_id=patient_id,
                        rule_name=self.name,
                        anomaly_events=[first_admission, event],
                        severity=Severity.WARNING,
                        description=f"患者 {patient_id} 存在事件间隔异常：入院后 {gap_hours:.1f} 小时未做任何操作",
                        details={
                            "admission_time": first_admission.timestamp.isoformat() if isinstance(first_admission.timestamp, datetime) else str(first_admission.timestamp),
                            "gap_hours": gap_hours,
                            "max_allowed_hours": self.max_gap_hours,
                        }
                    ))
                    break  # 每个患者只报一次

        return results


class AnomalyDetector:
    """异常检测器

    管理和执行所有异常检测规则
    """

    def __init__(self):
        self._rules: List[Rule] = []

    def add_rule(self, rule: Rule) -> None:
        """添加规则"""
        self._rules.append(rule)

    def remove_rule(self, rule_name: str) -> bool:
        """移除规则"""
        for i, rule in enumerate(self._rules):
            if rule.name == rule_name:
                self._rules.pop(i)
                return True
        return False

    def get_rules(self) -> List[str]:
        """获取所有规则名称"""
        return [rule.name for rule in self._rules]

    def run_all_rules(self, events: List[ScanEvent]) -> List[RuleResult]:
        """执行所有规则

        Args:
            events: 事件列表

        Returns:
            所有规则检测结果
        """
        all_results = []
        for rule in self._rules:
            try:
                results = rule.detect(events)
                all_results.extend(results)
            except Exception as e:
                # 规则执行失败不影响其他规则
                print(f"规则 {rule.name} 执行失败: {e}")
        return all_results

    def detect(self, events: List[ScanEvent]) -> List[RuleResult]:
        """检测异常（run_all_rules的别名）"""
        return self.run_all_rules(events)


def create_default_detector() -> AnomalyDetector:
    """创建默认异常检测器（包含所有基础规则）"""
    detector = AnomalyDetector()
    detector.add_rule(BillingBeforeExecutionRule())
    detector.add_rule(MissingExaminationRule())
    detector.add_rule(TimeSequenceRule())
    detector.add_rule(EventOrderRule())
    detector.add_rule(DuplicateEventRule())
    detector.add_rule(GapDetectionRule())
    return detector