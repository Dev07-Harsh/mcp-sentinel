"""Tests for schema mode test generation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcpsentinel.generation.schema_gen import SchemaTestGenerator
from mcpsentinel.models.enums import TestMode

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ToolInfo


class TestSchemaTestGenerator:
    def test_generates_valid_minimal_case(self, simple_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(simple_tool)

        valid_cases = [c for c in cases if "valid_minimal" in c.category]
        assert len(valid_cases) >= 1
        assert valid_cases[0].expected_behavior == "should_succeed"

    def test_generates_required_field_missing_cases(self, simple_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(simple_tool)

        missing_cases = [c for c in cases if "required_missing" in c.category]
        assert len(missing_cases) == len(simple_tool.required_params)
        for case in missing_cases:
            assert case.expected_behavior == "should_error"

    def test_all_cases_have_schema_mode(self, simple_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(simple_tool)

        for case in cases:
            assert case.mode == TestMode.SCHEMA

    def test_all_cases_have_unique_ids(self, simple_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(simple_tool)

        ids = [c.id for c in cases]
        assert len(ids) == len(set(ids))

    def test_generates_enum_cases(self, string_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(string_tool)

        enum_cases = [c for c in cases if "enum_" in c.category]
        assert len(enum_cases) >= 4  # all, books, movies, music

    def test_generates_boundary_cases_for_constrained_params(self, string_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(string_tool)

        boundary_cases = [c for c in cases if "boundary_" in c.category]
        assert len(boundary_cases) >= 1

    def test_generates_defaults_case_when_optional_params_exist(
        self, string_tool: ToolInfo
    ) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(string_tool)

        default_cases = [c for c in cases if "defaults_only" in c.category]
        assert len(default_cases) == 1
        assert default_cases[0].expected_behavior == "should_succeed"

    def test_no_defaults_case_for_all_required_tool(self, simple_tool: ToolInfo) -> None:
        gen = SchemaTestGenerator()
        cases = gen.generate(simple_tool)

        default_cases = [c for c in cases if "defaults_only" in c.category]
        assert len(default_cases) == 0
