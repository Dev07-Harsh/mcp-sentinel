"""Schema mode test generator.

Produces deterministic test cases from a tool's JSON Schema constraints:
valid inputs, required field omission, enum coverage, and boundary values.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from mcpsentinel.generation.base import BaseGenerator
from mcpsentinel.generation.strategies import ValueGenerator
from mcpsentinel.models.enums import TestMode
from mcpsentinel.models.test_case import TestCase

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ToolInfo

logger = logging.getLogger(__name__)


class SchemaTestGenerator(BaseGenerator):
    """Generates test cases by systematically exercising a tool's JSON Schema constraints.

    For each discovered tool, produces test cases that cover:
    - Valid inputs (minimal and full)
    - Required field omission
    - Default/optional field behavior
    - Enum value coverage
    - Boundary values at schema-defined limits

    The generator is deterministic — no randomness, no external dependencies.
    """

    def __init__(self) -> None:
        self._values = ValueGenerator()
        self._counter: dict[str, int] = {}

    def generate(self, tool: ToolInfo) -> list[TestCase]:
        """Generate schema-based test cases for the given tool.

        Args:
            tool: Analyzed tool metadata with parsed parameter info.

        Returns:
            Ordered list: valid inputs first, then invalid inputs.
        """
        cases: list[TestCase] = []

        cases.extend(self._valid_input_tests(tool))
        cases.extend(self._required_field_tests(tool))
        cases.extend(self._default_tests(tool))
        cases.extend(self._enum_tests(tool))
        cases.extend(self._boundary_valid_tests(tool))

        logger.info("Schema generator produced %d test(s) for tool '%s'", len(cases), tool.name)
        return cases

    def _valid_input_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Generate tests with valid inputs."""
        cases: list[TestCase] = []

        minimal_args = self._build_minimal_valid(tool)
        cases.append(
            self._make_case(
                tool=tool,
                category="valid_minimal",
                description="Minimal valid input (required fields only)",
                input_args=minimal_args,
                expected="should_succeed",
                tags=["valid", "minimal"],
            )
        )

        full_args = self._build_full_valid(tool)
        if full_args != minimal_args:
            cases.append(
                self._make_case(
                    tool=tool,
                    category="valid_full",
                    description="Full valid input (all fields populated)",
                    input_args=full_args,
                    expected="should_succeed",
                    tags=["valid", "full"],
                )
            )

        return cases

    def _required_field_tests(self, tool: ToolInfo) -> list[TestCase]:
        """For each required field, generate a test that omits it."""
        cases: list[TestCase] = []
        full_args = self._build_full_valid(tool)

        for field_name in tool.required_params:
            args = {k: v for k, v in full_args.items() if k != field_name}
            cases.append(
                self._make_case(
                    tool=tool,
                    category=f"required_missing_{field_name}",
                    description=f"Omit required field '{field_name}'",
                    input_args=args,
                    expected="should_error",
                    tags=["required_field", field_name],
                )
            )

        return cases

    def _default_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Test that defaults apply when only required fields are sent."""
        if not tool.optional_params:
            return []

        args = self._build_minimal_valid(tool)
        return [
            self._make_case(
                tool=tool,
                category="defaults_only",
                description="Only required fields — defaults should apply for optional",
                input_args=args,
                expected="should_succeed",
                tags=["defaults"],
            )
        ]

    def _enum_tests(self, tool: ToolInfo) -> list[TestCase]:
        """For each enum parameter, test every allowed value."""
        cases: list[TestCase] = []
        base_args = self._build_minimal_valid(tool)

        for param in tool.params:
            if not param.enum_values:
                continue
            for val in param.enum_values:
                args = {**base_args, param.name: val}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"enum_{param.name}_{val}",
                        description=f"Enum value '{val}' for parameter '{param.name}'",
                        input_args=args,
                        expected="should_succeed",
                        tags=["enum", param.name],
                    )
                )

        return cases

    def _boundary_valid_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Test values at the edge of valid boundaries."""
        cases: list[TestCase] = []
        base_args = self._build_minimal_valid(tool)

        for param in tool.params:
            for boundary in self._values.valid_boundaries(param):
                args = {**base_args, param.name: boundary.value}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"boundary_{param.name}_{boundary.label}",
                        description=f"Boundary value '{boundary.label}' for '{param.name}'",
                        input_args=args,
                        expected="should_succeed",
                        tags=["boundary", param.name],
                    )
                )

        return cases

    # ── helpers ───────────────────────────────────────────────────────────────

    def _build_minimal_valid(self, tool: ToolInfo) -> dict[str, Any]:
        """Build args with only required fields."""
        args: dict[str, Any] = {}
        for param in tool.params:
            if param.required:
                args[param.name] = self._values.valid_value(param)
        return args

    def _build_full_valid(self, tool: ToolInfo) -> dict[str, Any]:
        """Build args with all fields populated."""
        args: dict[str, Any] = {}
        for param in tool.params:
            args[param.name] = self._values.valid_values_full(param)
        return args

    def _make_case(
        self,
        tool: ToolInfo,
        category: str,
        description: str,
        input_args: dict[str, Any],
        expected: str,
        tags: list[str] | None = None,
    ) -> TestCase:
        """Create a TestCase with a unique ID."""
        key = f"{tool.name}__{category}"
        count = self._counter.get(key, 0)
        self._counter[key] = count + 1
        case_id = f"{tool.name}__schema__{category}__{count:03d}"

        return TestCase(
            id=case_id,
            tool_name=tool.name,
            mode=TestMode.SCHEMA,
            category=category,
            description=description,
            input_args=input_args,
            expected_behavior=expected,
            tags=tags or [],
        )
