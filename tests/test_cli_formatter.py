"""CLI formatter tests"""

import pytest
from datetime import datetime
from unittest.mock import patch
from io import StringIO

from src.cli.formatter import CLIFormatter


class TestCLIFormatter:
    """Test CLI formatter"""

    def test_format_anomaly_table_empty(self):
        """Test formatting empty anomaly list"""
        formatter = CLIFormatter()
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.format_anomaly_table([])
            mock_print.assert_called_once()

    def test_format_anomaly_table_with_data(self):
        """Test formatting anomaly list with data"""
        formatter = CLIFormatter()
        anomalies = [
            {
                "id": 1,
                "patient_id": "P001",
                "rule_name": "BillingBeforeExecution",
                "severity": "WARNING",
                "description": "Test description",
                "created_at": "2026-06-01 10:00:00"
            }
        ]
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.format_anomaly_table(anomalies)
            assert mock_print.called

    def test_format_trace_timeline_empty(self):
        """Test formatting empty trace timeline"""
        formatter = CLIFormatter()
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.format_trace_timeline("P001", [])
            mock_print.assert_called()

    def test_format_trace_timeline_with_events(self):
        """Test formatting trace timeline with events"""
        formatter = CLIFormatter()
        events = [
            {
                "event_type": "admission",
                "timestamp": "2026-06-01T10:00:00",
                "device_id": "DEV001",
                "operator_id": "OP001",
                "location": "ICU"
            },
            {
                "event_type": "examination",
                "timestamp": "2026-06-01T11:00:00",
                "device_id": "DEV002",
                "operator_id": "OP002",
                "location": "CT Room"
            }
        ]
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.format_trace_timeline("P001", events)
            assert mock_print.called

    def test_format_summary_stats(self):
        """Test formatting summary stats"""
        formatter = CLIFormatter()
        stats = {
            "total_anomalies": 100,
            "unique_patients": 50,
            "by_severity": {"WARNING": 60, "CRITICAL": 40},
            "by_rule": {"BillingBeforeExecution": 80, "TimeSequenceViolation": 20},
            "last_7_days": 25,
            "last_30_days": 75
        }
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.format_summary_stats(stats)
            assert mock_print.called

    def test_format_patient_trace(self):
        """Test formatting patient trace"""
        formatter = CLIFormatter()
        trace_data = {
            "events": [
                {"event_type": "admission", "timestamp": "2026-06-01T10:00:00"},
                {"event_type": "examination", "timestamp": "2026-06-01T11:00:00"}
            ],
            "anomalies": [],
            "time_range": "2026-06-01 10:00:00 - 2026-06-01 12:00:00"
        }
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.format_patient_trace("P001", trace_data)
            assert mock_print.called

    def test_output_json(self):
        """Test JSON output"""
        formatter = CLIFormatter()
        data = {"key": "value", "number": 42}
        result = formatter.output_json(data)
        assert '"key": "value"' in result
        assert '"number": 42' in result

    def test_output_json_to_file(self, tmp_path):
        """Test JSON output to file"""
        formatter = CLIFormatter()
        data = {"key": "value"}
        file_path = tmp_path / "output.json"
        result = formatter.output_json(data, str(file_path))
        assert file_path.exists()
        assert result

    def test_output_csv_empty(self):
        """Test CSV output with empty data"""
        formatter = CLIFormatter()
        with patch.object(formatter.console, 'print') as mock_print:
            formatter.output_csv([], "test.csv")
            mock_print.assert_called()

    def test_output_csv_with_data(self, tmp_path):
        """Test CSV output with data"""
        formatter = CLIFormatter()
        data = [
            {"patient_id": "P001", "rule_name": "Test", "severity": "WARNING"},
            {"patient_id": "P002", "rule_name": "Test2", "severity": "CRITICAL"}
        ]
        file_path = tmp_path / "output.csv"
        formatter.output_csv(data, str(file_path))
        assert file_path.exists()
        content = file_path.read_text(encoding="utf-8")
        assert "patient_id" in content
        assert "P001" in content

    def test_get_severity_style(self):
        """Test severity style mapping"""
        formatter = CLIFormatter()
        assert formatter._get_severity_style("CRITICAL") == "red bold"
        assert formatter._get_severity_style("WARNING") == "yellow bold"
        assert formatter._get_severity_style("INFO") == "blue"
        assert formatter._get_severity_style("UNKNOWN") == "white"

    def test_get_event_icon(self):
        """Test event icon mapping"""
        formatter = CLIFormatter()
        assert formatter._get_event_icon("admission") == "🏥"
        assert formatter._get_event_icon("examination") == "🔬"
        assert formatter._get_event_icon("medication") == "💊"
        assert formatter._get_event_icon("discharge") == "🏠"
        assert formatter._get_event_icon("billing") == "💰"
        assert formatter._get_event_icon("unknown") == "📋"

    def test_get_event_style(self):
        """Test event style mapping"""
        formatter = CLIFormatter()
        assert formatter._get_event_style("admission") == "green"
        assert formatter._get_event_style("examination") == "cyan"
        assert formatter._get_event_style("medication") == "magenta"
        assert formatter._get_event_style("discharge") == "blue"
        assert formatter._get_event_style("billing") == "yellow"
        assert formatter._get_event_style("unknown") == "white"

    def test_verbose_mode(self):
        """Test verbose mode"""
        formatter_verbose = CLIFormatter(verbose=True)
        formatter_normal = CLIFormatter(verbose=False)
        assert formatter_verbose.verbose is True
        assert formatter_normal.verbose is False