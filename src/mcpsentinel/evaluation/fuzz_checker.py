"""Fuzz mode checker — verifies server robustness under adversarial input.

Fuzz tests use "should_not_crash" expectation. The server may succeed or error,
but it must remain responsive and return structured responses.
"""

from __future__ import annotations

import logging

from mcpsentinel.evaluation.base import BaseChecker
from mcpsentinel.models.enums import FailureCategory, Severity, TestStatus
from mcpsentinel.models.test_result import CheckResult, TestResult, ToolCallLog

logger = logging.getLogger(__name__)

RESPONSE_TIME_THRESHOLD_MS = 10_000


class FuzzChecker(BaseChecker):
    """Checks test results for fuzz mode tests.

    Applies robustness checks:
    1. Server didn't crash (still responsive)
    2. If error, it's structured with a message
    3. Notes if invalid input was silently accepted
    4. Response time is reasonable
    """

    def check(self, result: TestResult) -> TestResult:
        """Apply fuzz checks and set status/category.

        Args:
            result: TestResult with call_log populated.

        Returns:
            Updated TestResult with checks, status, and category.
        """
        log = result.call_log
        checks: list[CheckResult] = []

        checks.append(_check_server_not_crashed(log))

        if log.response_received and log.is_error_response:
            checks.append(_check_structured_error(log))

        if log.response_received and not log.is_error_response:
            checks.append(_check_accepted_invalid_input(log))

        if log.response_received and log.response_content:
            checks.append(_check_response_structure(log))

        if log.duration_ms > RESPONSE_TIME_THRESHOLD_MS:
            checks.append(_check_response_time(log))

        result.checks = checks
        result.status = _derive_status(checks, log)
        result.failure_category = _derive_failure_category(checks)
        result.summary_message = _summarize(checks)
        return result


def _check_server_not_crashed(log: ToolCallLog) -> CheckResult:
    """Check that the server remained responsive."""
    is_crash = (
        not log.response_received
        and log.transport_error is not None
        and "Connection error" in log.transport_error
    )
    return CheckResult(
        check_name="server_not_crashed",
        passed=not is_crash,
        message=(
            "Server remained responsive"
            if not is_crash
            else f"Server may have crashed: {log.transport_error}"
        ),
        severity=Severity.CRITICAL,
    )


def _check_structured_error(log: ToolCallLog) -> CheckResult:
    """Check that error responses include a descriptive message."""
    has_message = bool(log.response_text and len(log.response_text.strip()) > 0)
    return CheckResult(
        check_name="structured_error_response",
        passed=has_message,
        message=(
            "Error response includes descriptive message"
            if has_message
            else "Error response has no message — unhelpful for debugging"
        ),
        severity=Severity.MEDIUM,
    )


def _check_accepted_invalid_input(log: ToolCallLog) -> CheckResult:
    """Note when a tool accepts potentially invalid input without error.

    This is informational (severity=low) — it's not necessarily wrong,
    but worth noting for the report.
    """
    return CheckResult(
        check_name="accepted_invalid_input",
        passed=True,
        message="Tool accepted potentially invalid input without error",
        severity=Severity.LOW,
    )


def _check_response_structure(log: ToolCallLog) -> CheckResult:
    """Validate response content items follow MCP protocol structure."""
    if not log.response_content:
        return CheckResult(
            check_name="response_structure",
            passed=True,
            message="No content to validate",
            severity=Severity.LOW,
        )

    issues: list[str] = []
    required_fields: dict[str, list[str]] = {
        "text": ["text"],
        "image": ["data", "mimeType"],
        "resource": ["uri"],
    }

    for i, item in enumerate(log.response_content):
        content_type = item.get("type", "unknown")
        required = required_fields.get(content_type, [])
        for field in required:
            if field not in item or item[field] is None:
                issues.append(f"item[{i}] type='{content_type}' missing '{field}'")

    return CheckResult(
        check_name="response_structure",
        passed=len(issues) == 0,
        message=(
            "Response content items follow MCP structure"
            if not issues
            else f"Invalid response structure: {'; '.join(issues)}"
        ),
        severity=Severity.LOW,
    )


def _check_response_time(log: ToolCallLog) -> CheckResult:
    """Check that response time is within acceptable limits."""
    return CheckResult(
        check_name="response_time",
        passed=False,
        message=f"Response took {log.duration_ms:.0f}ms (>{RESPONSE_TIME_THRESHOLD_MS}ms threshold)",
        severity=Severity.MEDIUM,
    )


def _derive_status(checks: list[CheckResult], log: ToolCallLog) -> TestStatus:
    """Derive the final test status from check results."""
    if log.transport_error and not log.response_received:
        return TestStatus.ERRORED

    critical_failed = any(not c.passed and c.severity == Severity.CRITICAL for c in checks)
    if critical_failed:
        return TestStatus.FAILED

    high_or_medium_failed = any(
        not c.passed and c.severity in (Severity.HIGH, Severity.MEDIUM) for c in checks
    )
    if high_or_medium_failed:
        return TestStatus.FAILED

    return TestStatus.PASSED


def _derive_failure_category(checks: list[CheckResult]) -> FailureCategory | None:
    """Classify the failure based on which checks failed."""
    failed_checks = [c for c in checks if not c.passed]
    if not failed_checks:
        return None

    failed_names = {c.check_name for c in failed_checks}

    if "server_not_crashed" in failed_names:
        return FailureCategory.CRASH

    if "response_time" in failed_names:
        return FailureCategory.TIMEOUT

    if "structured_error_response" in failed_names:
        return FailureCategory.IMPROPER_ERROR_HANDLING

    return FailureCategory.ROBUSTNESS_WEAKNESS


def _summarize(checks: list[CheckResult]) -> str:
    """Produce a one-line summary."""
    total = len(checks)
    passed = sum(1 for c in checks if c.passed)
    if passed == total:
        return f"All {total} checks passed"

    failed = [c for c in checks if not c.passed]
    first_fail = failed[0]
    return f"{passed}/{total} checks passed — {first_fail.check_name}: {first_fail.message}"
