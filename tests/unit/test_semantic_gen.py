"""Tests for semantic/context-aware value generation and fuzz payloads."""

from __future__ import annotations

from mcpsentinel.discovery.models import ParamInfo, ToolInfo
from mcpsentinel.generation.fuzz_gen import FuzzTestGenerator
from mcpsentinel.generation.strategies import ValueGenerator


class TestSemanticValueGeneration:
    def test_email_param_gets_email_value(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="email", schema_type="string", raw_schema={"type": "string"})
        result = gen.valid_value(param)
        assert "@" in result

    def test_url_param_gets_url_value(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="url", schema_type="string", raw_schema={"type": "string"})
        result = gen.valid_value(param)
        assert result.startswith("http")

    def test_id_param_gets_uuid_like_value(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="user_id", schema_type="string", raw_schema={"type": "string"})
        result = gen.valid_value(param)
        assert "-" in result  # UUID format

    def test_path_param_gets_path_value(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="file_path", schema_type="string", raw_schema={"type": "string"})
        result = gen.valid_value(param)
        assert "/" in result

    def test_token_param_gets_token_value(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="api_token", schema_type="string", raw_schema={"type": "string"})
        result = gen.valid_value(param)
        assert "token" in result.lower() or "sk-" in result

    def test_non_semantic_param_gets_generic(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="foobar", schema_type="string", raw_schema={"type": "string"})
        result = gen.valid_value(param)
        assert isinstance(result, str)

    def test_format_takes_precedence_over_semantic(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(
            name="email",
            schema_type="string",
            constraints={"format": "uri"},
            raw_schema={"type": "string", "format": "uri"},
        )
        result = gen.valid_value(param)
        assert result.startswith("http")  # format takes priority


class TestSemanticFuzzPayloads:
    def test_email_param_gets_email_payloads(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="email", schema_type="string", raw_schema={"type": "string"})
        payloads = gen.semantic_fuzz_payloads(param)
        assert len(payloads) > 0
        labels = [label for _, label, _ in payloads]
        assert any("email" in label for label in labels)

    def test_url_param_gets_url_payloads(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="url", schema_type="string", raw_schema={"type": "string"})
        payloads = gen.semantic_fuzz_payloads(param)
        assert len(payloads) > 0
        categories = [cat for _, _, cat in payloads]
        assert any("url" in cat for cat in categories)

    def test_non_semantic_param_gets_no_payloads(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="foobar", schema_type="string", raw_schema={"type": "string"})
        payloads = gen.semantic_fuzz_payloads(param)
        assert payloads == []

    def test_id_param_gets_id_payloads(self) -> None:
        gen = ValueGenerator()
        param = ParamInfo(name="user_id", schema_type="string", raw_schema={"type": "string"})
        payloads = gen.semantic_fuzz_payloads(param)
        assert len(payloads) > 0


class TestFuzzGenSemanticCases:
    def test_semantic_cases_generated_for_string_tool(self) -> None:
        tool = ToolInfo(
            name="lookup",
            description="Look up a user",
            input_schema={
                "type": "object",
                "properties": {"email": {"type": "string"}},
                "required": ["email"],
            },
            params=[
                ParamInfo(
                    name="email",
                    schema_type="string",
                    required=True,
                    raw_schema={"type": "string"},
                ),
            ],
            required_params=["email"],
            optional_params=[],
        )

        gen = FuzzTestGenerator()
        cases = gen.generate(tool)

        semantic_cases = [c for c in cases if "semantic" in c.category]
        assert len(semantic_cases) > 0
        assert all(c.expected_behavior == "should_not_crash" for c in semantic_cases)

    def test_no_semantic_cases_for_integer_only_tool(self) -> None:
        tool = ToolInfo(
            name="add",
            description="Add numbers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
            },
            params=[
                ParamInfo(
                    name="a", schema_type="integer", required=True, raw_schema={"type": "integer"}
                ),
                ParamInfo(
                    name="b", schema_type="integer", required=True, raw_schema={"type": "integer"}
                ),
            ],
            required_params=["a", "b"],
            optional_params=[],
        )

        gen = FuzzTestGenerator()
        cases = gen.generate(tool)

        semantic_cases = [c for c in cases if "semantic" in c.category]
        assert len(semantic_cases) == 0
