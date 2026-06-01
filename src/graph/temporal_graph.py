"""患者院内动线时序图谱构建引擎"""
from datetime import datetime
from typing import Dict, List, Any
from dataclasses import dataclass

from src.data.scan_event import ScanEvent


@dataclass
class TraceNode:
    """动线节点"""
    event: ScanEvent
    order: int  # 在时间线中的顺序


@dataclass
class TraceEdge:
    """动线边（事件之间的转移）"""
    from_event: ScanEvent
    to_event: ScanEvent
    gap_seconds: float


class TemporalGraph:
    """患者院内动线时序图谱构建引擎"""

    def __init__(self):
        self._events: List[ScanEvent] = []
        self._patient_traces: Dict[str, List[TraceNode]] = {}
        self._trace_edges: Dict[str, List[TraceEdge]] = {}

    def add_event(self, event: ScanEvent) -> None:
        """添加事件到图谱"""
        self._events.append(event)

    def build_patient_trace(self, patient_id: str) -> List[TraceNode]:
        """为单个患者构建动线图谱"""
        # 筛选该患者的所有事件
        patient_events = [e for e in self._events if e.patient_id == patient_id]
        # 按时间戳排序
        sorted_events = sorted(patient_events, key=lambda e: e.timestamp)

        # 构建时间线节点
        nodes = []
        for i, event in enumerate(sorted_events):
            node = TraceNode(event=event, order=i)
            nodes.append(node)

        self._patient_traces[patient_id] = nodes

        # 构建边
        edges = []
        for i in range(len(sorted_events) - 1):
            from_event = sorted_events[i]
            to_event = sorted_events[i + 1]

            # 计算时间间隔（秒）
            if isinstance(from_event.timestamp, str):
                from_ts = datetime.fromisoformat(from_event.timestamp.replace('Z', '+00:00'))
            else:
                from_ts = from_event.timestamp

            if isinstance(to_event.timestamp, str):
                to_ts = datetime.fromisoformat(to_event.timestamp.replace('Z', '+00:00'))
            else:
                to_ts = to_event.timestamp

            gap_seconds = (to_ts - from_ts).total_seconds()

            edge = TraceEdge(from_event=from_event, to_event=to_event, gap_seconds=gap_seconds)
            edges.append(edge)

        self._trace_edges[patient_id] = edges

        return nodes

    def get_trace_timeline(self, patient_id: str) -> List[Dict[str, Any]]:
        """获取患者动线时间线"""
        if patient_id not in self._patient_traces:
            self.build_patient_trace(patient_id)

        nodes = self._patient_traces[patient_id]
        timeline = []

        for node in nodes:
            event = node.event
            timeline.append({
                'order': node.order,
                'patient_id': event.patient_id,
                'event_type': event.event_type,
                'timestamp': event.timestamp.isoformat() if isinstance(event.timestamp, datetime) else str(event.timestamp),
                'device_id': event.device_id,
                'operator_id': event.operator_id,
            })

        return timeline

    def get_concurrent_events(self, patient_id: str, time_window_seconds: float = 60) -> List[Dict[str, Any]]:
        """检测并发事件（在time_window秒内的事件对）"""
        if patient_id not in self._patient_traces:
            self.build_patient_trace(patient_id)

        nodes = self._patient_traces[patient_id]
        concurrent_pairs = []

        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                node_i = nodes[i]
                node_j = nodes[j]

                if isinstance(node_i.event.timestamp, str):
                    ts_i = datetime.fromisoformat(node_i.event.timestamp.replace('Z', '+00:00'))
                else:
                    ts_i = node_i.event.timestamp

                if isinstance(node_j.event.timestamp, str):
                    ts_j = datetime.fromisoformat(node_j.event.timestamp.replace('Z', '+00:00'))
                else:
                    ts_j = node_j.event.timestamp

                gap = abs((ts_j - ts_i).total_seconds())

                if gap <= time_window_seconds:
                    concurrent_pairs.append({
                        'event1': {
                            'order': node_i.order,
                            'event_type': node_i.event.event_type,
                            'timestamp': ts_i.isoformat(),
                        },
                        'event2': {
                            'order': node_j.order,
                            'event_type': node_j.event.event_type,
                            'timestamp': ts_j.isoformat(),
                        },
                        'gap_seconds': gap,
                    })

        return concurrent_pairs

    def get_all_patients(self) -> List[str]:
        """获取所有患者ID"""
        return list(set(e.patient_id for e in self._events))

    def get_patient_edges(self, patient_id: str) -> List[Dict[str, Any]]:
        """获取患者的边信息"""
        if patient_id not in self._trace_edges:
            self.build_patient_trace(patient_id)

        edges = self._trace_edges.get(patient_id, [])
        result = []
        for edge in edges:
            result.append({
                'from_event_type': edge.from_event.event_type,
                'from_timestamp': edge.from_event.timestamp.isoformat() if isinstance(edge.from_event.timestamp, datetime) else str(edge.from_event.timestamp),
                'to_event_type': edge.to_event.event_type,
                'to_timestamp': edge.to_event.timestamp.isoformat() if isinstance(edge.to_event.timestamp, datetime) else str(edge.to_event.timestamp),
                'gap_seconds': edge.gap_seconds,
            })
        return result

    def to_dict(self) -> Dict[str, Any]:
        """图谱序列化为字典"""
        # 构建所有患者的trace（如果尚未构建）
        for patient_id in self.get_all_patients():
            if patient_id not in self._patient_traces:
                self.build_patient_trace(patient_id)

        traces = {}
        for patient_id in self._patient_traces:
            traces[patient_id] = {
                'nodes': [
                    {
                        'order': n.order,
                        'event_type': n.event.event_type,
                        'timestamp': n.event.timestamp.isoformat() if isinstance(n.event.timestamp, datetime) else str(n.event.timestamp),
                    }
                    for n in self._patient_traces[patient_id]
                ],
                'edges': self.get_patient_edges(patient_id),
            }
        return {
            'total_events': len(self._events),
            'total_patients': len(self._patient_traces),
            'traces': traces,
        }

    def to_json(self) -> str:
        """图谱序列化为JSON字符串"""
        import json
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def clear(self) -> None:
        """清空图谱数据"""
        self._events.clear()
        self._patient_traces.clear()
        self._trace_edges.clear()