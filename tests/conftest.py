"""Shared fixtures for MCPSentinel tests."""

from __future__ import annotations

import pytest

from mcpsentinel.discovery.models import ParamInfo, ToolInfo
from mcpsentinel.models.enums import TestMode
from mcpsentinel.models.test_case import TestCase
from mcpsentinel.models.test_result import ToolCallLog


@pytest.fixture()
def simple_tool() -> ToolInfo:
    """A simple tool with two required integer params."""
    return ToolInfo(
        name="add",
        description="Add two numbers",
        input_schema={
            "type": "object",
            "properties": {
                "a": {"type": "integer", "description": "First number"},
                "b": {"type": "integer", "description": "Second number"},
            },
            "required": ["a", "b"],
        },
        params=[
            ParamInfo(
                name="a",
                schema_type="integer",
                required=True,
                description="First number",
                raw_schema={"type": "integer", "description": "First number"},
            ),
            ParamInfo(
                name="b",
                schema_type="integer",
                required=True,
                description="Second number",
                raw_schema={"type": "integer", "description": "Second number"},
            ),
        ],
        required_params=["a", "b"],
        optional_params=[],
    )


@pytest.fixture()
def string_tool() -> ToolInfo:
    """A tool with a required string and optional integer with constraints."""
    return ToolInfo(
        name="search",
        description="Search for items",
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query",
                    "minLength": 1,
                    "maxLength": 200,
                },
                "limit": {
                    "type": "integer",
                    "description": "Max results",
                    "minimum": 1,
                    "maximum": 100,
                    "default": 10,
                },
                "category": {
                    "type": "string",
                    "description": "Category filter",
                    "enum": ["all", "books", "movies", "music"],
                },
            },
            "required": ["query"],
        },
        params=[
            ParamInfo(
                name="query",
                schema_type="string",
                required=True,
                description="Search query",
                constraints={"minLength": 1, "maxLength": 200},
                raw_schema={
                    "type": "string",
                    "description": "Search query",
                    "minLength": 1,
                    "maxLength": 200,
                },
            ),
            ParamInfo(
                name="limit",
                schema_type="integer",
                required=False,
                description="Max results",
                default=10,
                constraints={"minimum": 1, "maximum": 100},
                raw_schema={
                    "type": "integer",
                    "description": "Max results",
                    "minimum": 1,
                    "maximum": 100,
                    "default": 10,
                },
            ),
            ParamInfo(
                name="category",
                schema_type="string",
                required=False,
                description="Category filter",
                enum_values=["all", "books", "movies", "music"],
                raw_schema={
                    "type": "string",
                    "description": "Category filter",
                    "enum": ["all", "books", "movies", "music"],
                },
            ),
        ],
        required_params=["query"],
        optional_params=["limit", "category"],
    )


@pytest.fixture()
def sample_test_case() -> TestCase:
    """A simple test case fixture."""
    return TestCase(
        id="add__schema__valid_minimal__000",
        tool_name="add",
        mode=TestMode.SCHEMA,
        category="valid_minimal",
        description="Minimal valid input",
        input_args={"a": 50, "b": 50},
        expected_behavior="should_succeed",
        tags=["valid"],
    )


@pytest.fixture()
def successful_call_log() -> ToolCallLog:
    """A call log representing a successful tool call."""
    return ToolCallLog(
        timestamp="2025-01-01T00:00:00Z",
        tool_name="add",
        input_args={"a": 1, "b": 2},
        response_received=True,
        response_content=[{"type": "text", "text": "3"}],
        response_text="3",
        is_error_response=False,
        duration_ms=15.0,
    )


@pytest.fixture()
def error_call_log() -> ToolCallLog:
    """A call log representing a tool error response."""
    return ToolCallLog(
        timestamp="2025-01-01T00:00:00Z",
        tool_name="add",
        input_args={"a": None, "b": 2},
        response_received=True,
        response_content=[{"type": "text", "text": "Error: 'a' must be an integer"}],
        response_text="Error: 'a' must be an integer",
        is_error_response=True,
        error_message="Error: 'a' must be an integer",
        duration_ms=10.0,
    )


@pytest.fixture()
def timeout_call_log() -> ToolCallLog:
    """A call log representing a timeout."""
    return ToolCallLog(
        timestamp="2025-01-01T00:00:00Z",
        tool_name="add",
        input_args={"a": 1, "b": 2},
        response_received=False,
        transport_error="Timeout after 30s",
        duration_ms=30000.0,
    )
