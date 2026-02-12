"""Fuzz mode test generator.

Produces adversarial test cases designed to find robustness issues:
type mismatches, boundary violations, null injection, empty values,
invalid enums, extra fields, and injection payloads.
"""

from __future__ import annotations

import logging
import random
from typing import TYPE_CHECKING, Any

from mcpsentinel.generation.base import BaseGenerator
from mcpsentinel.generation.payloads import INJECTION_PAYLOADS
from mcpsentinel.generation.strategies import ValueGenerator
from mcpsentinel.models.enums import TestMode
from mcpsentinel.models.test_case import TestCase

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ToolInfo

logger = logging.getLogger(__name__)


class FuzzTestGenerator(BaseGenerator):
    """Generates adversarial test cases to probe tool robustness.

    For each tool, produces tests covering:
    - Type mismatches (string where integer expected, etc.)
    - Boundary violations (below min, above max)
    - Null injection (null for every parameter)
    - Empty values (empty string, zero, empty array/object)
    - Invalid enum values
    - Extra unexpected fields
    - Injection payloads (SQL, command, XSS, path traversal, etc.)

    All fuzz tests use expected_behavior="should_not_crash" — the server
    may succeed or error, but it must not crash.
    """

    def __init__(self, seed: int | None = None) -> None:
        self._values = ValueGenerator()
        self._seed = seed
        self._rng = random.Random(seed)
        self._counter: dict[str, int] = {}

    def generate(self, tool: ToolInfo) -> list[TestCase]:
        """Generate fuzz test cases for the given tool.

        Args:
            tool: Analyzed tool metadata with parsed parameter info.

        Returns:
            List of adversarial test cases.
        """
        cases: list[TestCase] = []

        cases.extend(self._type_mismatch_tests(tool))
        cases.extend(self._boundary_violation_tests(tool))
        cases.extend(self._null_injection_tests(tool))
        cases.extend(self._empty_value_tests(tool))
        cases.extend(self._invalid_enum_tests(tool))
        cases.extend(self._extra_field_tests(tool))
        cases.extend(self._injection_tests(tool))
        cases.extend(self._semantic_tests(tool))

        logger.info("Fuzz generator produced %d test(s) for tool '%s'", len(cases), tool.name)
        return cases

    def _type_mismatch_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send wrong types for each parameter."""
        cases: list[TestCase] = []
        base = self._build_valid(tool)

        for param in tool.params:
            for wrong_type, wrong_val in self._values.wrong_types(param):
                args = {**base, param.name: wrong_val}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"type_mismatch_{param.name}_{wrong_type}",
                        description=(
                            f"Send {wrong_type} for '{param.name}' (expected {param.schema_type})"
                        ),
                        input_args=args,
                        tags=["type_mismatch", param.name],
                    )
                )

        return cases

    def _boundary_violation_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send values outside valid boundaries."""
        cases: list[TestCase] = []
        base = self._build_valid(tool)

        for param in tool.params:
            for violation in self._values.boundary_violations(param):
                args = {**base, param.name: violation.value}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"boundary_violation_{param.name}_{violation.label}",
                        description=f"Boundary violation '{violation.label}' for '{param.name}'",
                        input_args=args,
                        tags=["boundary_violation", param.name],
                    )
                )

        return cases

    def _null_injection_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send null for each parameter."""
        cases: list[TestCase] = []
        base = self._build_valid(tool)

        for param in tool.params:
            args = {**base, param.name: None}
            cases.append(
                self._make_case(
                    tool=tool,
                    category=f"null_{param.name}",
                    description=f"Set '{param.name}' to null",
                    input_args=args,
                    tags=["null", param.name],
                )
            )

        return cases

    def _empty_value_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send empty/zero values for each parameter."""
        cases: list[TestCase] = []
        base = self._build_valid(tool)

        for param in tool.params:
            for empty in self._values.empty_values(param):
                args = {**base, param.name: empty.value}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"empty_{param.name}_{empty.label}",
                        description=f"Empty value '{empty.label}' for '{param.name}'",
                        input_args=args,
                        tags=["empty", param.name],
                    )
                )

        return cases

    def _invalid_enum_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send invalid values for enum-constrained parameters."""
        cases: list[TestCase] = []
        base = self._build_valid(tool)

        for param in tool.params:
            if not param.enum_values:
                continue
            args = {**base, param.name: "__INVALID_ENUM_VALUE__"}
            cases.append(
                self._make_case(
                    tool=tool,
                    category=f"invalid_enum_{param.name}",
                    description=f"Invalid enum value for '{param.name}'",
                    input_args=args,
                    tags=["invalid_enum", param.name],
                )
            )

        return cases

    def _extra_field_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send unexpected extra fields."""
        base = self._build_valid(tool)
        args = {
            **base,
            "__unexpected_field__": "surprise",
            "__admin__": True,
            "__debug__": {"level": "max"},
        }
        return [
            self._make_case(
                tool=tool,
                category="extra_fields",
                description="Send unexpected extra fields alongside valid input",
                input_args=args,
                tags=["extra_fields"],
            )
        ]

    def _injection_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send injection payloads to string parameters.

        When a seed is set, payloads are shuffled deterministically so that
        different seeds explore different orderings.
        """
        cases: list[TestCase] = []
        base = self._build_valid(tool)
        string_params = [p for p in tool.params if p.schema_type == "string"]

        payloads = list(INJECTION_PAYLOADS)
        if self._seed is not None:
            self._rng.shuffle(payloads)

        for param in string_params:
            for payload in payloads:
                args = {**base, param.name: payload.value}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"injection_{param.name}_{payload.label}",
                        description=f"Injection [{payload.category}]: {payload.label}",
                        input_args=args,
                        tags=["injection", payload.category, param.name],
                    )
                )

        return cases

    def _semantic_tests(self, tool: ToolInfo) -> list[TestCase]:
        """Send semantically targeted fuzz payloads based on parameter names."""
        cases: list[TestCase] = []
        base = self._build_valid(tool)
        string_params = [p for p in tool.params if p.schema_type == "string"]

        for param in string_params:
            for value, label, category in self._values.semantic_fuzz_payloads(param):
                args = {**base, param.name: value}
                cases.append(
                    self._make_case(
                        tool=tool,
                        category=f"semantic_{param.name}_{label}",
                        description=f"Semantic fuzz [{category}]: {label} for '{param.name}'",
                        input_args=args,
                        tags=["semantic", category, param.name],
                    )
                )

        return cases

    # ── helpers ───────────────────────────────────────────────────────────────

    def _build_valid(self, tool: ToolInfo) -> dict[str, Any]:
        """Build a valid baseline input to mutate from."""
        args: dict[str, Any] = {}
        for param in tool.params:
            args[param.name] = self._values.valid_value(param)
        return args

    def _make_case(
        self,
        tool: ToolInfo,
        category: str,
        description: str,
        input_args: dict[str, Any],
        tags: list[str] | None = None,
    ) -> TestCase:
        """Create a TestCase with a unique ID."""
        key = f"{tool.name}__{category}"
        count = self._counter.get(key, 0)
        self._counter[key] = count + 1
        case_id = f"{tool.name}__fuzz__{category}__{count:03d}"

        return TestCase(
            id=case_id,
            tool_name=tool.name,
            mode=TestMode.FUZZ,
            category=category,
            description=description,
            input_args=input_args,
            expected_behavior="should_not_crash",
            tags=tags or [],
        )
