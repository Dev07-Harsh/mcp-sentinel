"""Tests for fuzz mode checker."""

from __future__ import annotations

from mcpsentinel.evaluation.fuzz_checker import FuzzChecker
from mcpsentinel.models.enums import TestMode, TestStatus
from mcpsentinel.models.test_case import TestCase
from mcpsentinel.models.test_result import TestResult, ToolCallLog


def _make_fuzz_result(
    response_received: bool = True,
    is_error: bool = False,
    response_text: str | None = "ok",
    transport_error: str | None = None,
    duration_ms: float = 10.0,
) -> TestResult:
    """Helper to construct a fuzz TestResult."""
    case = TestCase(
        id="test__fuzz__check__000",
        tool_name="test",
        mode=TestMode.FUZZ,
        category="check",
        description="test",
        input_args={},
        expected_behavior="should_not_crash",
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
        duration_ms=duration_ms,
    )
    return TestResult(test_case=case, call_log=log)


class TestFuzzCheckerServerNotCrashed:
    def test_responsive_server_passes(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(response_received=True)

        checked = checker.check(result)

        assert checked.status == TestStatus.PASSED

    def test_connection_error_detected_as_crash(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(
            response_received=False,
            transport_error="Connection error: BrokenPipeError",
        )

        checked = checker.check(result)

        assert checked.status == TestStatus.ERRORED


class TestFuzzCheckerStructuredError:
    def test_error_with_message_passes(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(is_error=True, response_text="Invalid input: a is required")

        checked = checker.check(result)

        # Should pass — error is structured with a message
        structured_checks = [
            c for c in checked.checks if c.check_name == "structured_error_response"
        ]
        assert all(c.passed for c in structured_checks)

    def test_error_without_message_fails(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(is_error=True, response_text="")

        checked = checker.check(result)

        structured_checks = [
            c for c in checked.checks if c.check_name == "structured_error_response"
        ]
        assert len(structured_checks) == 1
        assert not structured_checks[0].passed


class TestFuzzCheckerResponseTime:
    def test_fast_response_no_time_check(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(duration_ms=50.0)

        checked = checker.check(result)

        time_checks = [c for c in checked.checks if c.check_name == "response_time"]
        assert len(time_checks) == 0  # not added for fast responses

    def test_slow_response_adds_failing_time_check(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(duration_ms=15000.0)

        checked = checker.check(result)

        time_checks = [c for c in checked.checks if c.check_name == "response_time"]
        assert len(time_checks) == 1
        assert not time_checks[0].passed
