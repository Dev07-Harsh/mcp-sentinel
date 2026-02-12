"""Tests for value generation strategies."""

from __future__ import annotations

import pytest

from mcpsentinel.discovery.models import ParamInfo
from mcpsentinel.generation.strategies import ValueGenerator


@pytest.fixture()
def generator() -> ValueGenerator:
    return ValueGenerator()


class TestValidValue:
    def test_string_param(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="q", schema_type="string", raw_schema={"type": "string"})
        result = generator.valid_value(param)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_integer_param(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="n", schema_type="integer", raw_schema={"type": "integer"})
        result = generator.valid_value(param)
        assert isinstance(result, int)

    def test_integer_with_bounds(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="n",
            schema_type="integer",
            constraints={"minimum": 10, "maximum": 20},
            raw_schema={"type": "integer", "minimum": 10, "maximum": 20},
        )
        result = generator.valid_value(param)
        assert 10 <= result <= 20

    def test_number_param(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="f", schema_type="number", raw_schema={"type": "number"})
        result = generator.valid_value(param)
        assert isinstance(result, float)

    def test_boolean_param(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="b", schema_type="boolean", raw_schema={"type": "boolean"})
        result = generator.valid_value(param)
        assert isinstance(result, bool)

    def test_enum_param_returns_first_value(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="color",
            schema_type="string",
            enum_values=["red", "green", "blue"],
            raw_schema={"type": "string", "enum": ["red", "green", "blue"]},
        )
        result = generator.valid_value(param)
        assert result == "red"

    def test_default_value_used(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="n",
            schema_type="integer",
            default=42,
            raw_schema={"type": "integer", "default": 42},
        )
        result = generator.valid_value(param)
        assert result == 42

    def test_array_param(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="items",
            schema_type="array",
            raw_schema={"type": "array", "items": {"type": "string"}},
        )
        result = generator.valid_value(param)
        assert isinstance(result, list)
        assert len(result) >= 1

    def test_object_param(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="config",
            schema_type="object",
            raw_schema={
                "type": "object",
                "properties": {"key": {"type": "string"}},
                "required": ["key"],
            },
        )
        result = generator.valid_value(param)
        assert isinstance(result, dict)


class TestWrongTypes:
    def test_string_gets_non_string_types(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="q", schema_type="string", raw_schema={"type": "string"})
        wrong = generator.wrong_types(param)
        type_names = [t for t, _ in wrong]
        assert "string" not in type_names
        assert "integer" in type_names
        assert "boolean" in type_names

    def test_integer_gets_non_integer_types(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="n", schema_type="integer", raw_schema={"type": "integer"})
        wrong = generator.wrong_types(param)
        type_names = [t for t, _ in wrong]
        assert "integer" not in type_names
        assert "string" in type_names


class TestBoundaryViolations:
    def test_integer_with_minimum(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="n",
            schema_type="integer",
            constraints={"minimum": 0},
            raw_schema={"type": "integer", "minimum": 0},
        )
        violations = generator.boundary_violations(param)
        labels = [v.label for v in violations]
        assert "below_minimum" in labels

    def test_string_with_max_length(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="q",
            schema_type="string",
            constraints={"maxLength": 100},
            raw_schema={"type": "string", "maxLength": 100},
        )
        violations = generator.boundary_violations(param)
        labels = [v.label for v in violations]
        assert "above_maxLength" in labels

    def test_integer_always_gets_extreme_values(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="n", schema_type="integer", raw_schema={"type": "integer"})
        violations = generator.boundary_violations(param)
        labels = [v.label for v in violations]
        assert "huge_number" in labels
        assert "huge_negative" in labels


class TestEmptyValues:
    def test_string_gets_empty_string(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="q", schema_type="string", raw_schema={"type": "string"})
        empties = generator.empty_values(param)
        assert any(e.value == "" for e in empties)

    def test_integer_gets_zero(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="n", schema_type="integer", raw_schema={"type": "integer"})
        empties = generator.empty_values(param)
        assert any(e.value == 0 for e in empties)

    def test_boolean_has_no_empty(self, generator: ValueGenerator) -> None:
        param = ParamInfo(name="b", schema_type="boolean", raw_schema={"type": "boolean"})
        empties = generator.empty_values(param)
        assert empties == []


class TestValidBoundaries:
    def test_integer_at_min_and_max(self, generator: ValueGenerator) -> None:
        param = ParamInfo(
            name="n",
            schema_type="integer",
            constraints={"minimum": 1, "maximum": 100},
            raw_schema={"type": "integer", "minimum": 1, "maximum": 100},
        )
        boundaries = generator.valid_boundaries(param)
        labels = [b.label for b in boundaries]
        assert "at_minimum" in labels
        assert "at_maximum" in labels
        values = [b.value for b in boundaries]
        assert 1 in values
        assert 100 in values
