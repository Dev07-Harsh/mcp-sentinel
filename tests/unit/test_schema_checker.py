"""Tests for schema mode checker."""

from __future__ import annotations

from mcpsentinel.evaluation.schema_checker import SchemaChecker
from mcpsentinel.models.enums import FailureCategory, TestMode, TestStatus
from mcpsentinel.models.test_case import TestCase
from mcpsentinel.models.test_result import TestResult, ToolCallLog


def _make_result(
    expected: str,
    response_received: bool = True,
    is_error: bool = False,
    response_text: str | None = "ok",
    transport_error: str | None = None,
) -> TestResult:
    """Helper to construct a TestResult for checker testing."""
    case = TestCase(
        id="test__schema__check__000",
        tool_name="test",
        mode=TestMode.SCHEMA,
        category="check",
        description="test",
        input_args={},
        expected_behavior=expected,
    )
    log = ToolCallLog(
        timestamp="2025-01-01T00:00:00Z",
        tool_name="test",
        input_args={},
        response_received=response_received,
        is_error_response=is_error,
        response_text=response_text,
        response_content=[{"type": "text", "text": response_text}] if response_text else None,
        transport_error=transport_error,
        duration_ms=10.0,
    )
    return TestResult(test_case=case, call_log=log)


class TestSchemaCheckerShouldSucceed:
    def test_valid_response_passes(self) -> None:
        checker = SchemaChecker()
        result = _make_result("should_succeed", response_text="result")

        checked = checker.check(result)

        assert checked.status == TestStatus.PASSED
        assert all(c.passed for c in checked.checks)

    def test_error_response_fails(self) -> None:
        checker = SchemaChecker()
        result = _make_result("should_succeed", is_error=True, response_text="Error: bad")

        checked = checker.check(result)

        assert checked.status == TestStatus.FAILED
        assert checked.failure_category is not None

    def test_transport_error_marks_errored(self) -> None:
        checker = SchemaChecker()
        result = _make_result(
            "should_succeed",
            response_received=False,
            transport_error="Timeout after 30s",
        )

        checked = checker.check(result)

        assert checked.status == TestStatus.ERRORED


class TestSchemaCheckerShouldError:
    def test_error_reported_passes(self) -> None:
        checker = SchemaChecker()
        result = _make_result("should_error", is_error=True, response_text="Invalid input")

        checked = checker.check(result)

        assert checked.status == TestStatus.PASSED

    def test_silent_success_fails(self) -> None:
        checker = SchemaChecker()
        result = _make_result("should_error", is_error=False, response_text="Accepted!")

        checked = checker.check(result)

        assert checked.status == TestStatus.FAILED
        assert checked.failure_category == FailureCategory.SCHEMA_VALIDATION
