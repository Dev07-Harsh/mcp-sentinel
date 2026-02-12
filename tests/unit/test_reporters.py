"""Tests for report renderers."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from mcpsentinel.models.enums import TestMode, TestStatus
from mcpsentinel.models.report import ModeSummary, Summary, TestReport, ToolReport
from mcpsentinel.models.test_case import TestCase
from mcpsentinel.models.test_result import TestResult, ToolCallLog
from mcpsentinel.reporting.json_reporter import JsonReporter
from mcpsentinel.reporting.junit_reporter import JunitReporter

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture()
def sample_report() -> TestReport:
    """Build a minimal but complete TestReport for testing reporters."""
    case = TestCase(
        id="add__schema__valid__000",
        tool_name="add",
        mode=TestMode.SCHEMA,
        category="valid",
        description="Valid input",
        input_args={"a": 1, "b": 2},
        expected_behavior="should_succeed",
    )
    log = ToolCallLog(
        timestamp="2025-01-01T00:00:00Z",
        tool_name="add",
        input_args={"a": 1, "b": 2},
        response_received=True,
        response_content=[{"type": "text", "text": "3"}],
        response_text="3",
        is_error_response=False,
        duration_ms=15.0,
    )
    result = TestResult(
        test_case=case,
        status=TestStatus.PASSED,
        call_log=log,
        checks=[],
        summary_message="All checks passed",
    )
    tool_report = ToolReport(
        tool_name="add",
        tool_description="Add two numbers",
        input_schema={"type": "object"},
        total_tests=1,
        passed=1,
        failed=0,
        errored=0,
        results=[result],
    )
    summary = Summary(
        total_tools_tested=1,
        total_tools_on_server=1,
        total_test_cases=1,
        total_passed=1,
        total_failed=0,
        total_errored=0,
        pass_rate=100.0,
        modes_run=[TestMode.SCHEMA],
        mode_summaries=[
            ModeSummary(mode=TestMode.SCHEMA, total=1, passed=1, failed=0, errored=0),
        ],
        duration_seconds=1.0,
    )
    return TestReport(
        mcpsentinel_version="0.1.0",
        timestamp="2025-01-01T00:00:00Z",
        server_info={"server_name": "test", "server_version": "1.0"},
        transport="stdio",
        config_used={},
        summary=summary,
        tool_reports=[tool_report],
        all_failures=[],
        call_logs=[log],
    )


class TestJsonReporter:
    def test_generates_valid_json_file(self, tmp_path: Path, sample_report: TestReport) -> None:
        reporter = JsonReporter()
        result_path = reporter.render(sample_report, tmp_path)

        assert result_path is not None
        assert result_path.exists()
        assert result_path.suffix == ".json"

        data = json.loads(result_path.read_text())
        assert data["summary"]["total_test_cases"] == 1
        assert data["summary"]["total_passed"] == 1

    def test_json_contains_call_logs(self, tmp_path: Path, sample_report: TestReport) -> None:
        reporter = JsonReporter()
        result_path = reporter.render(sample_report, tmp_path)

        data = json.loads(result_path.read_text())
        assert len(data["call_logs"]) == 1
        assert data["call_logs"][0]["tool_name"] == "add"


class TestJunitReporter:
    def test_generates_valid_xml_file(self, tmp_path: Path, sample_report: TestReport) -> None:
        reporter = JunitReporter()
        result_path = reporter.render(sample_report, tmp_path)

        assert result_path is not None
        assert result_path.exists()
        assert result_path.suffix == ".xml"

        content = result_path.read_text()
        assert "testsuites" in content
        assert 'name="MCPSentinel"' in content

    def test_xml_contains_test_cases(self, tmp_path: Path, sample_report: TestReport) -> None:
        reporter = JunitReporter()
        result_path = reporter.render(sample_report, tmp_path)

        content = result_path.read_text()
        assert "add__schema__valid__000" in content
