"""Test result models — detailed outcomes of test execution."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from mcpsentinel.models.enums import FailureCategory, Severity, TestStatus
from mcpsentinel.models.test_case import TestCase


class ToolCallLog(BaseModel):
    """Detailed log of a single MCP tool call.

    This is the full trace of what happened during one tools/call request.
    Every field is populated regardless of whether the call succeeded or failed.
    """

    timestamp: str = Field(
        description="ISO 8601 timestamp of when the call was initiated",
    )
    tool_name: str = Field(
        description="Name of the MCP tool that was called",
    )
    input_args: dict[str, Any] = Field(
        description="Exact arguments sent in the tools/call request",
    )
    raw_request: dict[str, Any] | None = Field(
        default=None,
        description="Full JSON-RPC request object (populated in verbose mode)",
    )

    response_received: bool = Field(
        default=False,
        description="Whether any response was received from the server",
    )
    raw_response: dict[str, Any] | None = Field(
        default=None,
        description="Full JSON-RPC response object (populated in verbose mode)",
    )
    response_content: list[dict[str, Any]] | None = Field(
        default=None,
        description="Parsed content array from the tool response",
    )
    response_text: str | None = Field(
        default=None,
        description="Extracted text content for convenience",
    )
    is_error_response: bool = Field(
        default=False,
        description="Value of the isError flag in the tool response",
    )
    error_message: str | None = Field(
        default=None,
        description="Extracted error message if the call returned an error",
    )

    duration_ms: float = Field(
        default=0.0,
        description="Wall-clock time for this call in milliseconds",
    )
    transport_error: str | None = Field(
        default=None,
        description="Transport-level error (timeout, broken pipe, etc.) if any",
    )


class CheckResult(BaseModel):
    """Result of a single check applied to a tool call response."""

    model_config = ConfigDict(frozen=True)

    check_name: str = Field(
        description="Identifier of the check, e.g. 'response_not_error'",
    )
    passed: bool = Field(
        description="Whether this check passed",
    )
    message: str = Field(
        description="Human-readable explanation of the check outcome",
    )
    severity: Severity = Field(
        description="How critical this check is: critical, high, medium, low",
    )


class TestResult(BaseModel):
    """Complete result of one test case execution.

    Combines the test case definition, the raw call log, the checker
    outcomes, and the final pass/fail determination.
    """

    test_case: TestCase = Field(
        description="The test case that was executed",
    )
    status: TestStatus = Field(
        default=TestStatus.ERRORED,
        description="Final status: passed, failed, errored, skipped",
    )
    call_log: ToolCallLog = Field(
        description="Detailed log of the MCP tool call",
    )
    checks: list[CheckResult] = Field(
        default_factory=list,
        description="All check results applied to this call",
    )
    failure_category: FailureCategory | None = Field(
        default=None,
        description="Classification of the failure, if applicable",
    )
    summary_message: str = Field(
        default="",
        description="One-line summary of the test outcome",
    )
