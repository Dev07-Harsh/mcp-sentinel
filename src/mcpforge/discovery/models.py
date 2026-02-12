"""Discovery data models — parsed tool and parameter metadata."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ParamInfo(BaseModel):
    """Parsed metadata for a single tool parameter.

    Extracted from the tool's inputSchema JSON Schema properties.
    """

    model_config = ConfigDict(frozen=True)

    name: str = Field(description="Parameter name")
    schema_type: str = Field(
        default="string",
        description="JSON Schema type: string, integer, number, boolean, array, object",
    )
    required: bool = Field(default=False, description="Whether this parameter is required")
    description: str | None = Field(default=None, description="Parameter description from schema")
    enum_values: list[Any] | None = Field(
        default=None,
        description="Allowed enum values, if specified",
    )
    default: Any | None = Field(default=None, description="Default value, if specified")
    constraints: dict[str, Any] = Field(
        default_factory=dict,
        description="Schema constraints: minimum, maximum, minLength, maxLength, pattern, etc.",
    )
    raw_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="The original JSON Schema for this parameter",
    )


class ToolInfo(BaseModel):
    """Parsed metadata for a single MCP tool.

    Contains everything needed to generate test cases: the tool's name,
    description, full input schema, and parsed parameter details.
    """

    model_config = ConfigDict(frozen=True)

    name: str = Field(description="Tool name as returned by tools/list")
    description: str | None = Field(default=None, description="Tool description")
    input_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="Full inputSchema JSON Schema object",
    )
    params: list[ParamInfo] = Field(
        default_factory=list,
        description="Parsed parameter metadata",
    )
    required_params: list[str] = Field(
        default_factory=list,
        description="Names of required parameters",
    )
    optional_params: list[str] = Field(
        default_factory=list,
        description="Names of optional parameters",
    )
