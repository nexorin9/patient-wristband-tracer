"""CLI彩色报表生成器模块

支持异常台账可视化输出
"""

from typing import List, Dict, Any, Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.tree import Tree


class CLIFormatter:
    """CLI彩色报表格式化器"""

    def __init__(self, verbose: bool = False):
        """初始化格式化器

        Args:
            verbose: 是否输出详细信息
        """
        self.verbose = verbose
        self.console = Console()

    def format_anomaly_table(self, anomalies: List[Dict[str, Any]]) -> None:
        """输出异常记录彩色表格

        Args:
            anomalies: 异常记录列表
        """
        if not anomalies:
            self.console.print("[yellow]未发现异常记录[/yellow]")
            return

        table = Table(title="异常台账记录", show_header=True, header_style="bold magenta")
        table.add_column("ID", style="cyan", width=4)
        table.add_column("患者ID", style="green", width=12)
        table.add_column("规则名称", style="yellow", width=20)
        table.add_column("严重程度", width=12)
        table.add_column("描述", style="white", width=40)
        table.add_column("创建时间", style="dim", width=20)

        for i, anomaly in enumerate(anomalies, 1):
            severity = anomaly.get("severity", "UNKNOWN")
            severity_style = self._get_severity_style(severity)

            table.add_row(
                str(i),
                anomaly.get("patient_id", ""),
                anomaly.get("rule_name", ""),
                f"[{severity_style}]{severity}[/{severity_style}]",
                anomaly.get("description", ""),
                anomaly.get("created_at", ""),
            )

        self.console.print(table)
        self.console.print(f"\n[dim]共发现 {len(anomalies)} 条异常记录[/dim]")

    def format_trace_timeline(self, patient_id: str, events: List[Dict[str, Any]]) -> None:
        """输出患者动线时间线

        Args:
            patient_id: 患者ID
            events: 事件列表（已按时间排序）
        """
        if not events:
            self.console.print(f"[yellow]患者 {patient_id} 无相关事件记录[/yellow]")
            return

        self.console.print(Panel(f"[bold]患者动线时间线: {patient_id}[/bold]"))

        tree = Tree(f"[cyan]📍 {patient_id}[/cyan]")

        for event in events:
            event_type = event.get("event_type", "")
            timestamp = event.get("timestamp", "")
            device_id = event.get("device_id", "")
            operator_id = event.get("operator_id", "")
            location = event.get("location", "")

            event_icon = self._get_event_icon(event_type)
            event_style = self._get_event_style(event_type)

            desc = f"{event_icon} [bold {event_style}]{event_type}[/bold {event_style}] - {timestamp}"
            if location:
                desc += f" @ {location}"
            if self.verbose and device_id:
                desc += f" (设备: {device_id})"
            if self.verbose and operator_id:
                desc += f" (操作员: {operator_id})"

            tree.add(desc)

        self.console.print(tree)

    def format_summary_stats(self, stats: Dict[str, Any]) -> None:
        """输出汇总统计

        Args:
            stats: 统计数据
        """
        total = stats.get("total_anomalies", 0)
        unique_patients = stats.get("unique_patients", 0)
        by_severity = stats.get("by_severity", {})
        by_rule = stats.get("by_rule", {})
        last_7_days = stats.get("last_7_days", 0)
        last_30_days = stats.get("last_30_days", 0)

        self.console.print(Panel("[bold]异常汇总统计[/bold]"))

        # 总览卡片
        overview = Table(show_header=False, box=None, padding=(0, 2))
        overview.add_column("指标", style="cyan")
        overview.add_column("数值", style="bold white")

        overview.add_row("总异常数", f"[bold yellow]{total}[/bold yellow]")
        overview.add_row("涉及患者数", f"[bold green]{unique_patients}[/bold green]")
        overview.add_row("最近7天", f"[bold blue]{last_7_days}[/bold blue]")
        overview.add_row("最近30天", f"[bold blue]{last_30_days}[/bold blue]")

        self.console.print(overview)
        self.console.print()

        # 按严重程度统计
        if by_severity:
            severity_table = Table(title="按严重程度分布", show_header=True)
            severity_table.add_column("严重程度", style="cyan")
            severity_table.add_column("数量", style="bold white")

            for severity, count in by_severity.items():
                severity_style = self._get_severity_style(severity)
                severity_table.add_row(
                    f"[{severity_style}]{severity}[/{severity_style}]",
                    str(count)
                )

            self.console.print(severity_table)
            self.console.print()

        # 按规则统计
        if by_rule:
            rule_table = Table(title="按规则分布", show_header=True)
            rule_table.add_column("规则名称", style="yellow")
            rule_table.add_column("数量", style="bold white")

            for rule, count in sorted(by_rule.items(), key=lambda x: x[1], reverse=True):
                rule_table.add_row(rule, str(count))

            self.console.print(rule_table)

    def format_patient_trace(self, patient_id: str, trace_data: Dict[str, Any]) -> None:
        """输出单个患者动线详情

        Args:
            patient_id: 患者ID
            trace_data: 动线数据
        """
        self.console.print(Panel(f"[bold]患者详情: {patient_id}[/bold]"))

        events = trace_data.get("events", [])
        anomalies = trace_data.get("anomalies", [])

        if events:
            self.console.print(f"[cyan]事件数:[/cyan] {len(events)}")
            self.console.print(f"[cyan]时间范围:[/cyan] {trace_data.get('time_range', 'N/A')}")
            self.console.print()

            # 事件时序
            self.console.print("[bold]事件序列:[/bold]")
            for i, event in enumerate(events, 1):
                event_type = event.get("event_type", "")
                timestamp = event.get("timestamp", "")
                event_style = self._get_event_style(event_type)
                self.console.print(
                    f"  {i}. [{event_style}]{event_type}[/{event_style}] @ {timestamp}"
                )

        if anomalies:
            self.console.print()
            self.console.print(f"[bold red]发现 {len(anomalies)} 个异常:[/bold red]")
            for anomaly in anomalies:
                rule_name = anomaly.get("rule_name", "")
                description = anomaly.get("description", "")
                severity = anomaly.get("severity", "")
                severity_style = self._get_severity_style(severity)
                self.console.print(
                    f"  ⚠ [bold] [{severity_style}]{severity}[/{severity_style}] {rule_name}[/bold]: {description}"
                )

        if not events and not anomalies:
            self.console.print("[yellow]无相关记录[/yellow]")

    def output_json(self, data: Any, file_path: Optional[str] = None) -> str:
        """输出JSON格式

        Args:
            data: 要输出的数据
            file_path: 文件路径（可选）

        Returns:
            JSON字符串
        """
        import json

        json_str = json.dumps(data, ensure_ascii=False, indent=2, default=str)

        if file_path:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(json_str)
            self.console.print(f"[green]已保存到 {file_path}[/green]")

        return json_str

    def output_csv(self, data: List[Dict[str, Any]], file_path: str) -> None:
        """输出CSV格式

        Args:
            data: 要输出的数据
            file_path: 文件路径
        """
        if not data:
            self.console.print("[yellow]无数据可导出[/yellow]")
            return

        import csv

        keys = data[0].keys()
        with open(file_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(data)

        self.console.print(f"[green]已保存到 {file_path}[/green]")

    def _get_severity_style(self, severity: str) -> str:
        """获取严重程度样式"""
        styles = {
            "CRITICAL": "red bold",
            "WARNING": "yellow bold",
            "INFO": "blue",
        }
        return styles.get(severity.upper(), "white")

    def _get_event_icon(self, event_type: str) -> str:
        """获取事件图标"""
        icons = {
            "admission": "🏥",
            "examination": "🔬",
            "medication": "💊",
            "discharge": "🏠",
            "billing": "💰",
        }
        return icons.get(event_type.lower(), "📋")

    def _get_event_style(self, event_type: str) -> str:
        """获取事件样式"""
        styles = {
            "admission": "green",
            "examination": "cyan",
            "medication": "magenta",
            "discharge": "blue",
            "billing": "yellow",
        }
        return styles.get(event_type.lower(), "white")