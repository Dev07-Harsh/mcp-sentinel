"""Test case model — the unit of work in MCPSentinel."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mcpsentinel.models.enums import TestMode

VALID_BEHAVIORS = frozenset({"should_succeed", "should_error", "should_not_crash"})


class TestCase(BaseModel):
    """A single test case to be executed against an MCP tool.

    Each test case specifies exactly one tool call with its arguments
    and the expected behavior of the server in response.
    """

    model_config = ConfigDict(frozen=True)

    id: str = Field(
        description="Unique identifier: tool__mode__category__seq",
    )
    tool_name: str = Field(
        description="Name of the MCP tool under test",
    )
    mode: TestMode = Field(
        description="Testing mode that generated this case",
    )
    category: str = Field(
        description="Test category, e.g. 'null_injection', 'boundary_violation'",
    )
    description: str = Field(
        description="Human-readable description of what this test verifies",
    )
    input_args: dict[str, Any] = Field(
        description="Arguments to pass to the MCP tools/call request",
    )
    expected_behavior: str = Field(
        description="One of: should_succeed, should_error, should_not_crash",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Searchable tags for filtering and grouping",
    )

    @field_validator("expected_behavior")
    @classmethod
    def validate_expected_behavior(cls, value: str) -> str:
        """Ensure expected_behavior is one of the allowed values."""
        if value not in VALID_BEHAVIORS:
            msg = f"expected_behavior must be one of {sorted(VALID_BEHAVIORS)}, got '{value}'"
            raise ValueError(msg)
        return value
