"""CLI主入口集成测试"""

import sys
import os
import json
import tempfile
from pathlib import Path
from datetime import datetime
from click.testing import CliRunner

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cli.main import cli


class TestCLI:
    """CLI主入口测试"""

    def setup_method(self):
        """每个测试方法前的设置"""
        self.runner = CliRunner()
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test_ledger.db"

    def test_cli_help(self):
        """测试 CLI 帮助命令"""
        result = self.runner.invoke(cli, ["--help"], obj={})
        assert result.exit_code == 0
        assert "患者腕带动线图谱追踪器" in result.output

    def test_analyze_command(self):
        """测试 analyze 命令"""
        # 创建测试数据文件
        test_csv = Path(self.temp_dir) / "test_events.csv"
        test_csv.write_text(
            "patient_id,event_type,timestamp,device_id,operator_id\n"
            "P001,admission,2024-01-01 08:00:00,D001,O001\n"
            "P001,examination,2024-01-01 09:00:00,D002,O002\n"
            "P001,billing,2024-01-01 08:30:00,D001,O001\n"
            "P001,discharge,2024-01-01 18:00:00,D001,O001\n",
            encoding="utf-8"
        )

        output_dir = Path(self.temp_dir) / "output"
        result = self.runner.invoke(
            cli,
            [
                "--db", str(self.db_path),
                "analyze",
                str(test_csv),
                "--output-dir", str(output_dir)
            ],
            obj={}
        )

        # 检查命令执行
        assert result.exit_code == 0, f"Command failed: {result.output}"
        assert "成功解析" in result.output or "分析" in result.output

    def test_ledger_command(self):
        """测试 ledger 命令"""
        result = self.runner.invoke(
            cli,
            ["--db", str(self.db_path), "ledger", "--days", "7"],
            obj={}
        )
        # ledger 命令应该能执行（即使没有数据）
        assert result.exit_code == 0

    def test_export_command_json(self):
        """测试 export 命令 (JSON)"""
        output_file = Path(self.temp_dir) / "export.json"
        result = self.runner.invoke(
            cli,
            [
                "--db", str(self.db_path),
                "export",
                "--format", "json",
                "--output", str(output_file)
            ],
            obj={}
        )
        # 即使没有数据也不应该报错
        assert result.exit_code == 0

    def test_summary_command(self):
        """测试 summary 命令"""
        result = self.runner.invoke(
            cli,
            ["--db", str(self.db_path), "summary"],
            obj={}
        )
        assert result.exit_code == 0

    def test_trace_command(self):
        """测试 trace 命令"""
        result = self.runner.invoke(
            cli,
            ["--db", str(self.db_path), "trace", "P001"],
            obj={}
        )
        assert result.exit_code == 0

    def test_ledger_with_severity_filter(self):
        """测试 ledger 命令按严重程度过滤"""
        result = self.runner.invoke(
            cli,
            ["--db", str(self.db_path), "ledger", "--severity", "CRITICAL"],
            obj={}
        )
        assert result.exit_code == 0


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])