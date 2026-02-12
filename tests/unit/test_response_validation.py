"""Tests for response schema/structure validation in checkers."""

from __future__ import annotations

from mcpsentinel.evaluation.fuzz_checker import FuzzChecker
from mcpsentinel.evaluation.schema_checker import SchemaChecker
from mcpsentinel.models.enums import TestMode
from mcpsentinel.models.test_case import TestCase
from mcpsentinel.models.test_result import TestResult, ToolCallLog


def _make_schema_result(
    response_content: list[dict] | None = None,
    response_text: str | None = "ok",
    is_error: bool = False,
) -> TestResult:
    case = TestCase(
        id="test__schema__rv__000",
        tool_name="test",
        mode=TestMode.SCHEMA,
        category="check",
        description="test",
        input_args={},
        expected_behavior="should_succeed",
    )
    log = ToolCallLog(
        timestamp="2025-01-01T00:00:00Z",
        tool_name="test",
        input_args={},
        response_received=True,
        is_error_response=is_error,
        response_text=response_text,
        response_content=response_content,
        duration_ms=10.0,
    )
    return TestResult(test_case=case, call_log=log)


def _make_fuzz_result(
    response_content: list[dict] | None = None,
    response_text: str | None = "ok",
) -> TestResult:
    case = TestCase(
        id="test__fuzz__rv__000",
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
        response_received=True,
        is_error_response=False,
        response_text=response_text,
        response_content=response_content,
        duration_ms=10.0,
    )
    return TestResult(test_case=case, call_log=log)


class TestSchemaResponseStructure:
    def test_valid_text_content_passes(self) -> None:
        checker = SchemaChecker()
        result = _make_schema_result(
            response_content=[{"type": "text", "text": "hello"}],
        )
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert structure_checks[0].passed

    def test_text_content_missing_text_field_fails(self) -> None:
        checker = SchemaChecker()
        result = _make_schema_result(
            response_content=[{"type": "text"}],
        )
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert not structure_checks[0].passed
        assert "missing 'text'" in structure_checks[0].message

    def test_image_content_missing_data_fails(self) -> None:
        checker = SchemaChecker()
        result = _make_schema_result(
            response_content=[{"type": "image", "mimeType": "image/png"}],
        )
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert not structure_checks[0].passed
        assert "missing 'data'" in structure_checks[0].message

    def test_resource_content_missing_uri_fails(self) -> None:
        checker = SchemaChecker()
        result = _make_schema_result(
            response_content=[{"type": "resource"}],
        )
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert not structure_checks[0].passed
        assert "missing 'uri'" in structure_checks[0].message

    def test_no_content_passes(self) -> None:
        checker = SchemaChecker()
        result = _make_schema_result(response_content=None)
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert structure_checks[0].passed


class TestFuzzResponseStructure:
    def test_valid_text_content_passes(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(
            response_content=[{"type": "text", "text": "ok"}],
        )
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert structure_checks[0].passed

    def test_missing_field_detected(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(
            response_content=[{"type": "text"}],
        )
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        assert len(structure_checks) == 1
        assert not structure_checks[0].passed

    def test_no_content_skips_check(self) -> None:
        checker = FuzzChecker()
        result = _make_fuzz_result(response_content=None)
        checked = checker.check(result)
        structure_checks = [c for c in checked.checks if c.check_name == "response_structure"]
        # No response_content → check not added
        assert len(structure_checks) == 0
