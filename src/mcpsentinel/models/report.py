"""Report models — structured output of a full test run."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from mcpsentinel.models.enums import TestMode
from mcpsentinel.models.test_result import TestResult, ToolCallLog


class ToolReport(BaseModel):
    """Test results grouped by a single MCP tool."""

    tool_name: str = Field(description="Name of the tool")
    tool_description: str | None = Field(default=None, description="Tool description from server")
    input_schema: dict[str, Any] = Field(description="The tool's inputSchema")
    total_tests: int = Field(description="Total test cases run for this tool")
    passed: int = Field(description="Count of passed tests")
    failed: int = Field(description="Count of failed tests")
    errored: int = Field(description="Count of errored tests")
    results: list[TestResult] = Field(description="All individual test results")
    failure_categories: dict[str, int] = Field(
        default_factory=dict,
        description="Failure category → count mapping",
    )


class ModeSummary(BaseModel):
    """Summary statistics for a single testing mode."""

    mode: TestMode = Field(description="The testing mode")
    total: int = Field(description="Total tests in this mode")
    passed: int = Field(description="Passed count")
    failed: int = Field(description="Failed count")
    errored: int = Field(description="Errored count")


class Summary(BaseModel):
    """Aggregate summary of the entire test run."""

    total_tools_tested: int = Field(description="Number of tools that were tested")
    total_tools_on_server: int = Field(description="Total tools discovered on server")
    total_test_cases: int = Field(description="Total test cases executed")
    total_passed: int = Field(description="Total passed")
    total_failed: int = Field(description="Total failed")
    total_errored: int = Field(description="Total errored")
    pass_rate: float = Field(description="Pass rate as a percentage (0-100)")
    modes_run: list[TestMode] = Field(description="Which modes were executed")
    mode_summaries: list[ModeSummary] = Field(description="Per-mode breakdown")
    duration_seconds: float = Field(description="Total wall-clock time in seconds")
    failure_categories: dict[str, int] = Field(
        default_factory=dict,
        description="Aggregated failure categories across all tools",
    )


class TestReport(BaseModel):
    """Top-level report encompassing an entire MCPSentinel test run.

    This is the data model serialized to JSON, rendered to HTML,
    and printed to the terminal. It contains everything.
    """

    mcpsentinel_version: str = Field(description="MCPSentinel version used")
    timestamp: str = Field(description="ISO 8601 timestamp of the test run")
    server_info: dict[str, Any] = Field(description="Server name, version from initialize")
    transport: str = Field(description="Transport type used (stdio/sse)")
    config_used: dict[str, Any] = Field(description="Effective configuration snapshot")
    summary: Summary = Field(description="Aggregate summary")
    tool_reports: list[ToolReport] = Field(description="Per-tool test results")
    all_failures: list[TestResult] = Field(description="Quick access to all failed results")
    call_logs: list[ToolCallLog] = Field(description="Every tool call log, chronologically")
