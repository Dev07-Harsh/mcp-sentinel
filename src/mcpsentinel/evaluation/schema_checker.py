"""Schema mode checker — verifies tool responses match expected behavior.

For "should_succeed" tests: response should be non-error with content.
For "should_error" tests: response should report an error with a message.
"""

from __future__ import annotations

import logging

from mcpsentinel.evaluation.base import BaseChecker
from mcpsentinel.models.enums import FailureCategory, Severity, TestStatus
from mcpsentinel.models.test_result import CheckResult, TestResult, ToolCallLog

logger = logging.getLogger(__name__)

RESPONSE_TIME_THRESHOLD_MS = 5_000


class SchemaChecker(BaseChecker):
    """Checks test results for schema mode tests.

    Applies different check sets based on expected_behavior:
    - should_succeed: no transport error, isError=false, has content
    - should_error: no transport error, isError=true, has error message
    """

    def check(self, result: TestResult) -> TestResult:
        """Apply schema checks and set status/category.

        Args:
            result: TestResult with call_log populated.

        Returns:
            Updated TestResult with checks, status, and category.
        """
        case = result.test_case
        log = result.call_log
        checks: list[CheckResult] = []

        if case.expected_behavior == "should_succeed":
            checks.append(_check_no_transport_error(log))
            checks.append(_check_is_error_false(log))
            checks.append(_check_has_content(log))
            checks.append(_check_content_types_valid(log))
            checks.append(_check_response_structure(log))
            if log.duration_ms > RESPONSE_TIME_THRESHOLD_MS:
                checks.append(_check_response_time(log))

        elif case.expected_behavior == "should_error":
            checks.append(_check_no_transport_error(log))
            checks.append(_check_error_reported(log))
            checks.append(_check_error_message_exists(log))
            checks.append(_check_response_structure(log))

        result.checks = checks
        result.status = _derive_status(checks, log)
        result.failure_category = _derive_failure_category(checks, case.expected_behavior)
        result.summary_message = _summarize(checks)
        return result


def _check_no_transport_error(log: ToolCallLog) -> CheckResult:
    """Check that no transport-level error occurred."""
    return CheckResult(
        check_name="no_transport_error",
        passed=log.transport_error is None,
        message=(
            "No transport errors"
            if log.transport_error is None
            else f"Transport error: {log.transport_error}"
        ),
        severity=Severity.CRITICAL,
    )


def _check_is_error_false(log: ToolCallLog) -> CheckResult:
    """Check that the tool response has isError=false."""
    return CheckResult(
        check_name="response_not_error",
        passed=log.response_received and not log.is_error_response,
        message=(
            "Tool returned isError=false as expected"
            if log.response_received and not log.is_error_response
            else f"Tool returned isError=true: {log.response_text or '(no message)'}"
        ),
        severity=Severity.HIGH,
    )


def _check_has_content(log: ToolCallLog) -> CheckResult:
    """Check that the response has at least one content entry."""
    has_content = bool(log.response_content and len(log.response_content) > 0)
    return CheckResult(
        check_name="has_content",
        passed=has_content,
        message=(
            f"Response has {len(log.response_content or [])} content item(s)"
            if has_content
            else "Response has no content"
        ),
        severity=Severity.MEDIUM,
    )


def _check_content_types_valid(log: ToolCallLog) -> CheckResult:
    """Check that content types are recognized MCP types."""
    valid_types = {"text", "image", "resource"}
    if not log.response_content:
        return CheckResult(
            check_name="content_types_valid",
            passed=True,
            message="No content to validate",
            severity=Severity.LOW,
        )

    types_found = {item.get("type", "unknown") for item in log.response_content}
    invalid = types_found - valid_types
    return CheckResult(
        check_name="content_types_valid",
        passed=len(invalid) == 0,
        message=(
            f"All content types valid: {types_found}"
            if not invalid
            else f"Unknown content types: {invalid}"
        ),
        severity=Severity.LOW,
    )


def _check_response_structure(log: ToolCallLog) -> CheckResult:
    """Validate response content items follow the MCP protocol structure.

    Each content item must have proper fields for its type:
    - text: must have a 'text' field
    - image: must have 'data' and 'mimeType' fields
    - resource: must have a 'uri' field
    """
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
            "All content items have valid MCP structure"
            if not issues
            else f"Invalid response structure: {'; '.join(issues)}"
        ),
        severity=Severity.MEDIUM,
    )


def _check_response_time(log: ToolCallLog) -> CheckResult:
    """Flag responses that exceed the acceptable time threshold."""
    return CheckResult(
        check_name="response_time",
        passed=False,
        message=f"Response took {log.duration_ms:.0f}ms (>{RESPONSE_TIME_THRESHOLD_MS}ms threshold)",
        severity=Severity.MEDIUM,
    )


def _check_error_reported(log: ToolCallLog) -> CheckResult:
    """For invalid inputs, verify the tool reports an error."""
    error_reported = (
        log.is_error_response or log.transport_error is not None or not log.response_received
    )
    return CheckResult(
        check_name="error_reported_for_invalid_input",
        passed=error_reported,
        message=(
            "Tool correctly reported error for invalid input"
            if error_reported
            else "Tool silently accepted invalid input — this may hide bugs"
        ),
        severity=Severity.MEDIUM,
    )


def _check_error_message_exists(log: ToolCallLog) -> CheckResult:
    """Check that an error response includes a descriptive message."""
    has_message = bool(log.response_text and len(log.response_text.strip()) > 0)
    return CheckResult(
        check_name="error_message_exists",
        passed=has_message,
        message=(
            f"Error message present: '{(log.response_text or '')[:100]}'"
            if has_message
            else "Error response has no descriptive message"
        ),
        severity=Severity.LOW,
    )


def _derive_status(checks: list[CheckResult], log: ToolCallLog) -> TestStatus:
    """Derive the final test status from check results."""
    if log.transport_error:
        return TestStatus.ERRORED

    critical_failed = any(
        not c.passed and c.severity in (Severity.CRITICAL, Severity.HIGH) for c in checks
    )
    if critical_failed:
        return TestStatus.FAILED

    any_failed = any(not c.passed for c in checks)
    if any_failed:
        return TestStatus.FAILED

    return TestStatus.PASSED


def _derive_failure_category(
    checks: list[CheckResult],
    expected_behavior: str,
) -> FailureCategory | None:
    """Classify the failure based on which checks failed."""
    failed_checks = [c for c in checks if not c.passed]
    if not failed_checks:
        return None

    failed_names = {c.check_name for c in failed_checks}

    if "no_transport_error" in failed_names:
        return FailureCategory.CONNECTION_ERROR

    if "response_time" in failed_names:
        return FailureCategory.TIMEOUT

    if expected_behavior == "should_succeed" and "response_not_error" in failed_names:
        return FailureCategory.RUNTIME_ERROR

    if expected_behavior == "should_error" and "error_reported_for_invalid_input" in failed_names:
        return FailureCategory.SCHEMA_VALIDATION

    return FailureCategory.RUNTIME_ERROR


def _summarize(checks: list[CheckResult]) -> str:
    """Produce a one-line summary of the check results."""
    total = len(checks)
    passed = sum(1 for c in checks if c.passed)
    if passed == total:
        return f"All {total} checks passed"

    failed = [c for c in checks if not c.passed]
    first_fail = failed[0]
    return f"{passed}/{total} checks passed — {first_fail.check_name}: {first_fail.message}"
