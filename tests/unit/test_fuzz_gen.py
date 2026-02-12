"""Tests for fuzz mode test generation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcpsentinel.generation.fuzz_gen import FuzzTestGenerator
from mcpsentinel.models.enums import TestMode

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ToolInfo


class TestFuzzTestGenerator:
    def test_all_cases_have_fuzz_mode(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        for case in cases:
            assert case.mode == TestMode.FUZZ

    def test_all_cases_expect_should_not_crash(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        for case in cases:
            assert case.expected_behavior == "should_not_crash"

    def test_all_cases_have_unique_ids(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        ids = [c.id for c in cases]
        assert len(ids) == len(set(ids))

    def test_generates_type_mismatch_cases(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        type_cases = [c for c in cases if "type_mismatch" in c.category]
        assert len(type_cases) >= 2  # at least one per param

    def test_generates_null_cases_for_each_param(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        null_cases = [c for c in cases if c.category.startswith("null_")]
        assert len(null_cases) == len(simple_tool.params)

    def test_generates_extra_fields_case(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        extra_cases = [c for c in cases if "extra_fields" in c.category]
        assert len(extra_cases) == 1

    def test_generates_injection_tests_for_string_params(self, string_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(string_tool)

        injection_cases = [c for c in cases if "injection" in c.category]
        assert len(injection_cases) >= 10  # many payloads exist

    def test_no_injection_tests_for_integer_only_tool(self, simple_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(simple_tool)

        injection_cases = [c for c in cases if "injection" in c.category]
        assert len(injection_cases) == 0

    def test_generates_invalid_enum_cases(self, string_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(string_tool)

        enum_cases = [c for c in cases if "invalid_enum" in c.category]
        assert len(enum_cases) >= 1

    def test_generates_boundary_violation_cases(self, string_tool: ToolInfo) -> None:
        gen = FuzzTestGenerator()
        cases = gen.generate(string_tool)

        boundary_cases = [c for c in cases if "boundary_violation" in c.category]
        assert len(boundary_cases) >= 1
