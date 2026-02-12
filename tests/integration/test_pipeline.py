"""Integration tests — run the full MCPSentinel pipeline against a real MCP server.

These tests use the sample FastMCP server from tests/fixtures/sample_server.py.
Mark with @pytest.mark.integration so they can be skipped on CI without fastmcp.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mcpsentinel.config.loader import load_config
from mcpsentinel.execution.runner import TestRunner
from mcpsentinel.models.enums import TestMode, TestStatus

SAMPLE_SERVER = str(Path(__file__).parent.parent / "fixtures" / "sample_server.py")


def _make_config(
    modes: list[TestMode] | None = None,
    tools_pattern: str | None = None,
    timeout: int = 30,
) -> MCPSentinelConfig:  # noqa: F821
    """Build a config targeting the sample server."""
    return load_config(
        server_command=f"{sys.executable} {SAMPLE_SERVER}",
        transport="stdio",
        modes=modes or [TestMode.SCHEMA],
        timeout=timeout,
        tools_pattern=tools_pattern,
        quiet=True,
    )


@pytest.mark.integration
class TestFullPipeline:
    """End-to-end pipeline: connect → discover → generate → execute → check."""

    async def test_schema_mode_produces_results(self) -> None:
        config = _make_config(modes=[TestMode.SCHEMA])
        runner = TestRunner()
        report = await runner.run(config)

        assert report.summary.total_test_cases > 0
        assert report.summary.total_tools_tested > 0

    async def test_fuzz_mode_produces_results(self) -> None:
        config = _make_config(modes=[TestMode.FUZZ])
        runner = TestRunner()
        report = await runner.run(config)

        assert report.summary.total_test_cases > 0
        # Fuzz tests should not crash the server
        crash_count = sum(
            1
            for r in report.all_failures
            if r.failure_category and r.failure_category.value == "server_crash"
        )
        assert crash_count == 0

    async def test_both_modes_combined(self) -> None:
        config = _make_config(modes=[TestMode.SCHEMA, TestMode.FUZZ])
        runner = TestRunner()
        report = await runner.run(config)

        schema_results = [
            r
            for r in report.tool_reports
            for res in r.results
            if res.test_case.mode == TestMode.SCHEMA
        ]
        fuzz_results = [
            r
            for r in report.tool_reports
            for res in r.results
            if res.test_case.mode == TestMode.FUZZ
        ]
        assert len(schema_results) > 0
        assert len(fuzz_results) > 0

    async def test_tool_filter_narrows_scope(self) -> None:
        config = _make_config(tools_pattern="add")
        runner = TestRunner()
        report = await runner.run(config)

        assert report.summary.total_tools_tested == 1
        assert report.tool_reports[0].tool_name == "add"

    async def test_report_structure_complete(self) -> None:
        config = _make_config(modes=[TestMode.SCHEMA])
        runner = TestRunner()
        report = await runner.run(config)

        assert report.mcpsentinel_version is not None
        assert report.timestamp is not None
        assert report.transport == "stdio"
        assert report.summary.duration_seconds > 0
        assert len(report.tool_reports) > 0

        for tool_report in report.tool_reports:
            assert tool_report.tool_name
            assert tool_report.total_tests > 0
            assert (
                tool_report.passed + tool_report.failed + tool_report.errored
                == tool_report.total_tests
            )

    async def test_valid_inputs_should_pass(self) -> None:
        config = _make_config(modes=[TestMode.SCHEMA], tools_pattern="add")
        runner = TestRunner()
        report = await runner.run(config)

        # At least the valid_minimal and valid_full cases should pass
        passed_results = [
            r for tr in report.tool_reports for r in tr.results if r.status == TestStatus.PASSED
        ]
        assert len(passed_results) >= 1

    async def test_retry_ids_filters_cases(self) -> None:
        config = _make_config(modes=[TestMode.SCHEMA], tools_pattern="add")
        runner = TestRunner()

        # First run to get all case IDs
        report1 = await runner.run(config)
        all_ids = {r.test_case.id for tr in report1.tool_reports for r in tr.results}
        assert len(all_ids) > 1

        # Second run with only first ID
        first_id = next(iter(all_ids))
        runner2 = TestRunner()
        report2 = await runner2.run(config, retry_ids={first_id})

        assert report2.summary.total_test_cases == 1
