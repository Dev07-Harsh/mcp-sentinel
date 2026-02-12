"""Tests for the tool analyzer — including allOf/oneOf/anyOf resolution."""

from __future__ import annotations

from mcpsentinel.discovery.analyzer import _merge_into, _resolve_composed_schema


class TestResolveComposedSchema:
    def test_plain_schema_unchanged(self) -> None:
        schema = {
            "type": "object",
            "properties": {"a": {"type": "integer"}},
            "required": ["a"],
        }
        result = _resolve_composed_schema(schema)
        assert result == schema

    def test_allof_merges_properties(self) -> None:
        schema = {
            "allOf": [
                {"properties": {"a": {"type": "integer"}}, "required": ["a"]},
                {"properties": {"b": {"type": "string"}}, "required": ["b"]},
            ]
        }
        result = _resolve_composed_schema(schema)
        assert "a" in result["properties"]
        assert "b" in result["properties"]
        assert "a" in result["required"]
        assert "b" in result["required"]

    def test_allof_merges_constraints(self) -> None:
        schema = {
            "allOf": [
                {"properties": {"n": {"type": "integer", "minimum": 0}}},
                {"properties": {"n": {"type": "integer", "maximum": 100}}},
            ]
        }
        result = _resolve_composed_schema(schema)
        assert result["properties"]["n"]["maximum"] == 100

    def test_oneof_picks_first_with_properties(self) -> None:
        schema = {
            "oneOf": [
                {"properties": {"x": {"type": "string"}}, "required": ["x"]},
                {"properties": {"y": {"type": "integer"}}, "required": ["y"]},
            ]
        }
        result = _resolve_composed_schema(schema)
        assert "x" in result["properties"]
        # Second option should not be merged
        assert "y" not in result.get("properties", {})

    def test_anyof_picks_first_with_type(self) -> None:
        schema = {
            "anyOf": [
                {"type": "string"},
                {"type": "integer"},
            ]
        }
        result = _resolve_composed_schema(schema)
        assert result["type"] == "string"

    def test_nested_allof_resolved(self) -> None:
        schema = {
            "allOf": [
                {
                    "allOf": [
                        {"properties": {"a": {"type": "integer"}}},
                        {"properties": {"b": {"type": "string"}}},
                    ]
                },
                {"properties": {"c": {"type": "boolean"}}},
            ]
        }
        result = _resolve_composed_schema(schema)
        assert "a" in result["properties"]
        assert "b" in result["properties"]
        assert "c" in result["properties"]

    def test_depth_limit_prevents_infinite_recursion(self) -> None:
        # Create a schema that would recurse deeply
        schema: dict = {"allOf": [{"allOf": [{"type": "string"}]}]}
        # Should not raise even with nesting
        result = _resolve_composed_schema(schema, _depth=9)
        assert isinstance(result, dict)

    def test_allof_with_base_properties(self) -> None:
        schema = {
            "type": "object",
            "properties": {"base": {"type": "string"}},
            "allOf": [
                {"properties": {"extra": {"type": "integer"}}},
            ],
        }
        result = _resolve_composed_schema(schema)
        assert "base" in result["properties"]
        assert "extra" in result["properties"]


class TestMergeInto:
    def test_merges_properties(self) -> None:
        target: dict = {"properties": {"a": {"type": "int"}}}
        source: dict = {"properties": {"b": {"type": "str"}}}
        _merge_into(target, source)
        assert "a" in target["properties"]
        assert "b" in target["properties"]

    def test_merges_required(self) -> None:
        target: dict = {"required": ["a"]}
        source: dict = {"required": ["b"]}
        _merge_into(target, source)
        assert set(target["required"]) == {"a", "b"}

    def test_does_not_overwrite_existing_type(self) -> None:
        target: dict = {"type": "object"}
        source: dict = {"type": "string"}
        _merge_into(target, source)
        assert target["type"] == "object"

    def test_merges_constraints(self) -> None:
        target: dict = {"minimum": 0}
        source: dict = {"maximum": 100}
        _merge_into(target, source)
        assert target["minimum"] == 0
        assert target["maximum"] == 100
