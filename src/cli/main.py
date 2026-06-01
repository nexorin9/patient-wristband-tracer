"""CLI主入口模块

支持 analyze、ledger、export 命令
"""

import sys
import json
from pathlib import Path
from datetime import datetime, timedelta

import click

# 添加 src 目录到路径以便导入
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.data.parser import ScanEventParser
from src.graph.temporal_graph import TemporalGraph
from src.rules.anomaly_detector import create_default_detector
from src.db.ledger_db import LedgerDB
from src.cli.formatter import CLIFormatter


@click.group()
@click.option("--db", default="data/ledger.db", help="台账数据库路径")
@click.option("--verbose", is_flag=True, help="输出详细信息")
@click.pass_context
def cli(ctx, db, verbose):
    """患者腕带动线图谱追踪器 CLI

    接入院腕带扫码、检查扫码、发药扫码、出院扫码事件流，
    构建患者院内动线时序图谱，检测异常轨迹。
    """
    ctx.ensure_object(dict)
    ctx.obj["db_path"] = db
    ctx.obj["verbose"] = verbose
    ctx.obj["formatter"] = CLIFormatter(verbose=verbose)
    ctx.obj["db"] = LedgerDB(db_path=db)


@cli.command()
@click.argument("scan_events_csv", type=click.Path(exists=True))
@click.option("--output-dir", default="output", help="输出目录")
@click.pass_context
def analyze(ctx, scan_events_csv, output_dir):
    """分析扫码事件文件

    SCAN_EVENTS_CSV: 扫码事件 CSV 文件路径
    """
    formatter = ctx.obj["formatter"]
    db = ctx.obj["db"]

    # 创建输出目录
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 解析事件文件
    parser = ScanEventParser()
    events = parser.from_csv(Path(scan_events_csv))

    if not events:
        formatter.console.print("[red]错误：未能解析到任何事件[/red]")
        return

    formatter.console.print(f"[green]成功解析 {len(events)} 条事件[/green]")

    # 保存事件到数据库
    events_dict = [e.to_dict() for e in events]
    db.save_scan_events(events_dict)
    formatter.console.print("[green]已保存事件到数据库[/green]")

    # 构建时序图谱
    graph = TemporalGraph()
    for event in events:
        graph.add_event(event)

    # 获取所有患者
    patients = graph.get_all_patients()
    formatter.console.print(f"[cyan]共 {len(patients)} 名患者[/cyan]")

    # 运行异常检测
    detector = create_default_detector()
    all_results = detector.detect(events)

    formatter.console.print(f"[yellow]检测到 {len(all_results)} 条异常[/yellow]")

    # 保存异常到数据库
    for result in all_results:
        db.save_anomaly(
            patient_id=result.patient_id,
            rule_name=result.rule_name,
            anomaly_events=[e.to_dict() for e in result.anomaly_events],
            severity=result.severity.value,
            description=result.description
        )

    # 输出异常表格
    anomalies = db.query_anomalies(limit=1000)
    formatter.format_anomaly_table(anomalies)

    # 生成汇总统计
    stats = db.get_summary_stats()
    formatter.format_summary_stats(stats)

    # 保存分析结果到文件
    result_file = output_path / f"analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump({
            "total_events": len(events),
            "total_patients": len(patients),
            "total_anomalies": len(all_results),
            "anomalies": [r.to_dict() for r in all_results],
            "stats": stats
        }, f, ensure_ascii=False, indent=2, default=str)
    formatter.console.print(f"[green]分析结果已保存到 {result_file}[/green]")


@cli.command()
@click.option("--patient-id", help="患者ID")
@click.option("--severity", help="严重程度 (INFO/WARNING/CRITICAL)")
@click.option("--days", default=30, help="查询最近天数")
@click.pass_context
def ledger(ctx, patient_id, severity, days):
    """查询异常台账

    显示异常事件台账记录。
    """
    formatter = ctx.obj["formatter"]
    db = ctx.obj["db"]

    # 计算日期范围
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    # 查询异常
    anomalies = db.query_anomalies(
        patient_id=patient_id,
        severity=severity.upper() if severity else None,
        start_date=start_date,
        end_date=end_date,
        limit=1000
    )

    if not anomalies:
        formatter.console.print("[yellow]未发现异常记录[/yellow]")
        return

    formatter.format_anomaly_table(anomalies)

    # 显示汇总统计
    stats = db.get_summary_stats()
    formatter.format_summary_stats(stats)


@cli.command()
@click.option("--format", "output_format", type=click.Choice(["csv", "json", "xlsx"]), default="csv", help="导出格式")
@click.option("--patient-id", help="患者ID（可选）")
@click.option("--severity", help="严重程度")
@click.option("--output", "-o", help="输出文件路径")
@click.pass_context
def export(ctx, output_format, patient_id, severity, output):
    """导出异常台账

    导出异常记录到 CSV、JSON 或 Excel 文件。
    """
    formatter = ctx.obj["formatter"]
    db = ctx.obj["db"]

    # 查询异常
    anomalies = db.query_anomalies(
        patient_id=patient_id,
        severity=severity.upper() if severity else None,
        limit=10000
    )

    if not anomalies:
        formatter.console.print("[yellow]无数据可导出[/yellow]")
        return

    # 确定输出路径
    if not output:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output = f"export/anomalies_{timestamp}.{output_format}"
        Path(output).parent.mkdir(parents=True, exist_ok=True)

    # 导出
    if output_format == "json":
        formatter.output_json(anomalies, output)
    elif output_format == "csv":
        formatter.output_csv(anomalies, output)
    else:
        # xlsx - 使用 ExcelExporter
        try:
            from src.reports.excel_exporter import ExcelExporter
            exporter = ExcelExporter()
            exporter.export_anomaly_report(anomalies, output)
            formatter.console.print(f"[green]已导出到 {output}[/green]")
        except ImportError:
            formatter.console.print("[red]错误：openpyxl 未安装，无法导出 Excel[/red]")


@cli.command("trace")
@click.argument("patient_id")
@click.pass_context
def trace(ctx, patient_id):
    """查看患者动线

    显示指定患者的动线时间线。
    """
    formatter = ctx.obj["formatter"]
    db = ctx.obj["db"]

    # 获取患者事件
    events = db.get_patient_events(patient_id)

    if not events:
        formatter.console.print(f"[yellow]未找到患者 {patient_id} 的事件记录[/yellow]")
        return

    # 构建时间线
    timeline = []
    for event in events:
        timeline.append({
            "event_type": event["event_type"],
            "timestamp": event["timestamp"],
            "device_id": event.get("device_id"),
            "operator_id": event.get("operator_id"),
            "location": event.get("location"),
        })

    formatter.format_trace_timeline(patient_id, timeline)

    # 查询该患者的异常
    anomalies = db.query_anomalies(patient_id=patient_id, limit=100)
    if anomalies:
        formatter.console.print(f"\n[bold red]该患者有 {len(anomalies)} 条异常记录:[/bold red]")
        for a in anomalies:
            formatter.console.print(
                f"  ⚠ [{ctx.obj['formatter']._get_severity_style(a.get('severity', ''))}]"
                f"{a.get('severity', '')}[/] {a.get('rule_name', '')}: {a.get('description', '')}"
            )


@cli.command("summary")
@click.pass_context
def summary(ctx):
    """显示汇总统计

    显示异常台账的汇总统计数据。
    """
    formatter = ctx.obj["formatter"]
    db = ctx.obj["db"]

    stats = db.get_summary_stats()
    formatter.format_summary_stats(stats)


if __name__ == "__main__":
    cli(obj={})