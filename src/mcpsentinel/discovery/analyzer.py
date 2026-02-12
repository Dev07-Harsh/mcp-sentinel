"""Tool analyzer — discovers and parses MCP tool metadata."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from mcpsentinel.discovery.models import ParamInfo, ToolInfo
from mcpsentinel.errors import SchemaParseError

if TYPE_CHECKING:
    from mcp import ClientSession

logger = logging.getLogger(__name__)


class ToolAnalyzer:
    """Discovers tools via tools/list and parses their schemas into ToolInfo.

    Handles pagination, missing descriptions, and schema parsing errors
    gracefully — a single unparseable tool doesn't block the rest.
    """

    async def analyze(self, session: ClientSession) -> list[ToolInfo]:
        """Discover all tools and parse their metadata.

        Args:
            session: An initialized MCP ClientSession.

        Returns:
            List of ToolInfo objects for all discovered tools.
        """
        raw_tools = await self._list_all_tools(session)
        logger.info("Discovered %d raw tool(s) from server", len(raw_tools))

        tools: list[ToolInfo] = []
        for raw in raw_tools:
            try:
                tool_info = self._parse_tool(raw)
                tools.append(tool_info)
            except SchemaParseError as exc:
                logger.warning("Skipping tool: %s", exc)

        logger.info("Successfully parsed %d tool(s)", len(tools))
        return tools

    async def _list_all_tools(self, session: ClientSession) -> list[Any]:
        """Fetch all tools, handling pagination if present."""
        all_tools = []
        cursor = None

        while True:
            if cursor:
                result = await session.list_tools(cursor=cursor)
            else:
                result = await session.list_tools()

            all_tools.extend(result.tools)

            next_cursor = getattr(result, "nextCursor", None) or getattr(
                result, "next_cursor", None
            )
            if not next_cursor:
                break
            cursor = next_cursor

        return all_tools

    def _parse_tool(self, raw_tool: Any) -> ToolInfo:
        """Parse a single raw MCP tool into a ToolInfo.

        Args:
            raw_tool: A tool object from the MCP tools/list response.

        Returns:
            Parsed ToolInfo with parameter metadata.

        Raises:
            SchemaParseError: If the tool's schema can't be parsed.
        """
        name = getattr(raw_tool, "name", None)
        if not name:
            raise SchemaParseError("(unnamed)", "Tool has no 'name' field")

        description = getattr(raw_tool, "description", None)
        input_schema = getattr(raw_tool, "inputSchema", {}) or {}

        if isinstance(input_schema, str):
            raise SchemaParseError(name, "inputSchema is a string, expected a JSON Schema object")

        resolved_schema = _resolve_composed_schema(input_schema)
        properties = resolved_schema.get("properties", {})
        required_list = resolved_schema.get("required", [])

        params: list[ParamInfo] = []
        for prop_name, prop_schema in properties.items():
            resolved_prop = _resolve_composed_schema(prop_schema)
            param = self._parse_param(prop_name, resolved_prop, prop_name in required_list)
            params.append(param)

        required_params = [p.name for p in params if p.required]
        optional_params = [p.name for p in params if not p.required]

        logger.debug(
            "Parsed tool '%s': %d params (%d required, %d optional)",
            name,
            len(params),
            len(required_params),
            len(optional_params),
        )

        return ToolInfo(
            name=name,
            description=description,
            input_schema=input_schema,
            params=params,
            required_params=required_params,
            optional_params=optional_params,
        )

    def _parse_param(
        self,
        name: str,
        schema: dict[str, Any],
        is_required: bool,
    ) -> ParamInfo:
        """Parse a single JSON Schema property into ParamInfo."""
        schema_type = schema.get("type", "string")

        if isinstance(schema_type, list):
            schema_type = schema_type[0] if schema_type else "string"

        constraints: dict[str, Any] = {}
        for key in (
            "minimum",
            "maximum",
            "exclusiveMinimum",
            "exclusiveMaximum",
            "minLength",
            "maxLength",
            "pattern",
            "minItems",
            "maxItems",
            "uniqueItems",
            "minProperties",
            "maxProperties",
        ):
            if key in schema:
                constraints[key] = schema[key]

        return ParamInfo(
            name=name,
            schema_type=schema_type,
            required=is_required,
            description=schema.get("description"),
            enum_values=schema.get("enum"),
            default=schema.get("default"),
            constraints=constraints,
            raw_schema=schema,
        )


def _resolve_composed_schema(schema: dict[str, Any], _depth: int = 0) -> dict[str, Any]:
    """Resolve allOf/oneOf/anyOf composition into a flat schema.

    - allOf: merges all sub-schemas (properties, required, constraints).
    - oneOf/anyOf: picks the first sub-schema that has properties or a type.
    - Recursion is capped at 10 levels to prevent infinite loops from circular refs.
    """
    if _depth > 10:
        return schema

    merged = dict(schema)

    if "allOf" in merged:
        sub_schemas = merged.pop("allOf")
        for sub in sub_schemas:
            resolved = _resolve_composed_schema(sub, _depth + 1)
            _merge_into(merged, resolved)

    for keyword in ("oneOf", "anyOf"):
        if keyword in merged:
            sub_schemas = merged.pop(keyword)
            for sub in sub_schemas:
                resolved = _resolve_composed_schema(sub, _depth + 1)
                if resolved.get("properties") or resolved.get("type"):
                    _merge_into(merged, resolved)
                    break

    return merged


def _merge_into(target: dict[str, Any], source: dict[str, Any]) -> None:
    """Merge source schema into target, combining properties and required lists."""
    if "properties" in source:
        target.setdefault("properties", {}).update(source["properties"])
    if "required" in source:
        existing = set(target.get("required", []))
        existing.update(source["required"])
        target["required"] = sorted(existing)
    for key in ("type", "description", "default"):
        if key in source and key not in target:
            target[key] = source[key]
    for key in (
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "minLength",
        "maxLength",
        "pattern",
        "minItems",
        "maxItems",
        "enum",
        "format",
    ):
        if key in source:
            target[key] = source[key]
