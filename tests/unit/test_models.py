"""Tests for data models — serialization, validation, and round-trips."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mcpsentinel.models.enums import (
    ExitCode,
    Severity,
    TestMode,
    TestStatus,
)
from mcpsentinel.models.test_case import TestCase
from mcpsentinel.models.test_result import CheckResult, TestResult, ToolCallLog


class TestEnums:
    def test_test_mode_values(self) -> None:
        assert TestMode.SCHEMA.value == "schema"
        assert TestMode.FUZZ.value == "fuzz"

    def test_test_status_values(self) -> None:
        assert TestStatus.PASSED.value == "passed"
        assert TestStatus.FAILED.value == "failed"
        assert TestStatus.ERRORED.value == "errored"
        assert TestStatus.SKIPPED.value == "skipped"

    def test_exit_code_values(self) -> None:
        assert ExitCode.SUCCESS == 0
        assert ExitCode.TESTS_FAILED == 1
        assert ExitCode.CONFIG_ERROR == 2
        assert ExitCode.NO_TOOLS == 3


class TestTestCase:
    def test_valid_creation(self) -> None:
        case = TestCase(
            id="add__schema__valid__000",
            tool_name="add",
            mode=TestMode.SCHEMA,
            category="valid",
            description="Test valid input",
            input_args={"a": 1, "b": 2},
            expected_behavior="should_succeed",
        )
        assert case.tool_name == "add"
        assert case.mode == TestMode.SCHEMA
        assert case.tags == []

    def test_invalid_expected_behavior_raises(self) -> None:
        with pytest.raises(ValueError, match="expected_behavior must be one of"):
            TestCase(
                id="test__001",
                tool_name="test",
                mode=TestMode.SCHEMA,
                category="test",
                description="test",
                input_args={},
                expected_behavior="invalid_value",
            )

    def test_valid_behaviors_accepted(self) -> None:
        for behavior in ("should_succeed", "should_error", "should_not_crash"):
            case = TestCase(
                id="test__001",
                tool_name="test",
                mode=TestMode.FUZZ,
                category="test",
                description="test",
                input_args={},
                expected_behavior=behavior,
            )
            assert case.expected_behavior == behavior

    def test_frozen_model(self) -> None:
        case = TestCase(
            id="test__001",
            tool_name="test",
            mode=TestMode.SCHEMA,
            category="test",
            description="test",
            input_args={},
            expected_behavior="should_succeed",
        )
        with pytest.raises(ValidationError):
            case.tool_name = "changed"  # type: ignore[misc]

    def test_serialization_round_trip(self) -> None:
        case = TestCase(
            id="add__fuzz__null_a__000",
            tool_name="add",
            mode=TestMode.FUZZ,
            category="null_a",
            description="Set a to null",
            input_args={"a": None, "b": 1},
            expected_behavior="should_not_crash",
            tags=["null", "a"],
        )
        data = case.model_dump(mode="json")
        restored = TestCase.model_validate(data)
        assert restored == case


class TestToolCallLog:
    def test_default_values(self) -> None:
        log = ToolCallLog(
            timestamp="2025-01-01T00:00:00Z",
            tool_name="test",
            input_args={},
        )
        assert log.response_received is False
        assert log.is_error_response is False
        assert log.duration_ms == 0.0
        assert log.transport_error is None

    def test_successful_call_log(self, successful_call_log: ToolCallLog) -> None:
        assert successful_call_log.response_received is True
        assert successful_call_log.is_error_response is False
        assert successful_call_log.response_text == "3"
        assert successful_call_log.transport_error is None


class TestCheckResult:
    def test_creation(self) -> None:
        check = CheckResult(
            check_name="test_check",
            passed=True,
            message="All good",
            severity=Severity.HIGH,
        )
        assert check.passed is True
        assert check.severity == Severity.HIGH


class TestTestResult:
    def test_creation_with_defaults(self, sample_test_case: TestCase) -> None:
        log = ToolCallLog(
            timestamp="2025-01-01T00:00:00Z",
            tool_name="add",
            input_args={"a": 50, "b": 50},
        )
        result = TestResult(
            test_case=sample_test_case,
            call_log=log,
        )
        assert result.status == TestStatus.ERRORED
        assert result.checks == []
        assert result.failure_category is None
