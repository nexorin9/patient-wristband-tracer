"""时序图谱构建引擎测试"""
import pytest
from datetime import datetime, timedelta

from src.data.scan_event import ScanEvent
from src.graph.temporal_graph import TemporalGraph, TraceNode, TraceEdge


def create_test_event(
    patient_id: str,
    event_type: str,
    timestamp: datetime,
    device_id: str = "DEVICE001",
    operator_id: str = "OP001",
) -> ScanEvent:
    """创建测试用扫码事件"""
    return ScanEvent(
        patient_id=patient_id,
        event_type=event_type,
        timestamp=timestamp,
        device_id=device_id,
        operator_id=operator_id,
    )


class TestTemporalGraph:
    """TemporalGraph 单元测试"""

    def test_add_event(self):
        """测试添加事件"""
        graph = TemporalGraph()
        event = create_test_event(
            patient_id="P001",
            event_type="admission",
            timestamp=datetime(2026, 1, 1, 9, 0, 0),
        )
        graph.add_event(event)
        assert len(graph.get_all_patients()) == 1
        assert "P001" in graph.get_all_patients()

    def test_build_patient_trace_single(self):
        """测试为单个患者构建动线"""
        graph = TemporalGraph()

        # 添加多个事件
        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0)),
            create_test_event("P001", "medication", datetime(2026, 1, 1, 11, 0, 0)),
            create_test_event("P001", "discharge", datetime(2026, 1, 1, 12, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        nodes = graph.build_patient_trace("P001")

        assert len(nodes) == 4
        assert nodes[0].event.event_type == "admission"
        assert nodes[1].event.event_type == "examination"
        assert nodes[2].event.event_type == "medication"
        assert nodes[3].event.event_type == "discharge"
        assert nodes[0].order == 0
        assert nodes[1].order == 1

    def test_build_patient_trace_ordering(self):
        """测试事件按时间排序"""
        graph = TemporalGraph()

        # 添加乱序事件
        events = [
            create_test_event("P001", "discharge", datetime(2026, 1, 1, 12, 0, 0)),
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "medication", datetime(2026, 1, 1, 11, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        nodes = graph.build_patient_trace("P001")

        # 验证按时间排序
        assert nodes[0].event.event_type == "admission"
        assert nodes[1].event.event_type == "examination"
        assert nodes[2].event.event_type == "medication"
        assert nodes[3].event.event_type == "discharge"

    def test_get_trace_timeline(self):
        """测试获取动线时间线"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        timeline = graph.get_trace_timeline("P001")

        assert len(timeline) == 2
        assert timeline[0]["event_type"] == "admission"
        assert timeline[1]["event_type"] == "examination"
        assert "order" in timeline[0]
        assert "patient_id" in timeline[0]
        assert "timestamp" in timeline[0]

    def test_get_concurrent_events(self):
        """测试检测并发事件"""
        graph = TemporalGraph()

        # 添加两个在60秒内的事件
        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 9, 0, 30)),  # 30秒后，<60s
            create_test_event("P001", "medication", datetime(2026, 1, 1, 11, 0, 0)),  # 超过60秒
        ]
        for e in events:
            graph.add_event(e)

        concurrent = graph.get_concurrent_events("P001", time_window_seconds=60)

        assert len(concurrent) == 1  # 只有第一对是并发的
        assert concurrent[0]["event1"]["event_type"] == "admission"
        assert concurrent[0]["event2"]["event_type"] == "examination"

    def test_get_concurrent_events_no_concurrent(self):
        """测试无并发事件情况"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "discharge", datetime(2026, 1, 1, 12, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        concurrent = graph.get_concurrent_events("P001", time_window_seconds=60)

        assert len(concurrent) == 0

    def test_get_patient_edges(self):
        """测试获取患者边信息"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        edges = graph.get_patient_edges("P001")

        assert len(edges) == 1
        assert edges[0]["from_event_type"] == "admission"
        assert edges[0]["to_event_type"] == "examination"
        assert edges[0]["gap_seconds"] == 3600.0  # 1小时

    def test_to_dict(self):
        """测试图谱序列化为字典"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        result = graph.to_dict()

        assert result["total_events"] == 2
        assert result["total_patients"] == 1
        assert "P001" in result["traces"]

    def test_to_json(self):
        """测试图谱序列化为JSON"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        json_str = graph.to_json()

        assert isinstance(json_str, str)
        assert '"P001"' in json_str
        assert '"admission"' in json_str

    def test_clear(self):
        """测试清空图谱"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        graph.clear()

        assert len(graph.get_all_patients()) == 0

    def test_multiple_patients(self):
        """测试多患者图谱"""
        graph = TemporalGraph()

        events = [
            create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P002", "admission", datetime(2026, 1, 1, 9, 0, 0)),
            create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0)),
        ]
        for e in events:
            graph.add_event(e)

        patients = graph.get_all_patients()

        assert len(patients) == 2
        assert "P001" in patients
        assert "P002" in patients

        # P001 的时间线
        timeline_p001 = graph.get_trace_timeline("P001")
        assert len(timeline_p001) == 2

        # P002 的时间线
        timeline_p002 = graph.get_trace_timeline("P002")
        assert len(timeline_p002) == 1

    def test_trace_node_dataclass(self):
        """测试 TraceNode 数据类"""
        event = create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0))
        node = TraceNode(event=event, order=0)

        assert node.event == event
        assert node.order == 0

    def test_trace_edge_dataclass(self):
        """测试 TraceEdge 数据类"""
        from_event = create_test_event("P001", "admission", datetime(2026, 1, 1, 9, 0, 0))
        to_event = create_test_event("P001", "examination", datetime(2026, 1, 1, 10, 0, 0))
        edge = TraceEdge(from_event=from_event, to_event=to_event, gap_seconds=3600.0)

        assert edge.from_event == from_event
        assert edge.to_event == to_event
        assert edge.gap_seconds == 3600.0