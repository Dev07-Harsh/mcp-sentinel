"""Value generation strategies for JSON Schema types.

Produces concrete values from schema constraints for use in test cases.
Handles all JSON Schema primitive types, arrays, and objects.
Includes semantic name-based heuristics for contextually appropriate values.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ParamInfo

logger = logging.getLogger(__name__)

# Format → valid example value
_FORMAT_EXAMPLES: dict[str, str] = {
    "date-time": datetime.now(tz=timezone.utc).isoformat(),
    "date": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d"),
    "time": "14:30:00Z",
    "email": "test@example.com",
    "uri": "https://example.com/resource",
    "url": "https://example.com/resource",
    "hostname": "example.com",
    "ipv4": "192.0.2.1",
    "ipv6": "2001:db8::1",
    "uuid": str(uuid.uuid4()),
}

# Semantic name patterns → (value, fuzz_payloads)
# Used to generate contextually appropriate values based on parameter names.
_SEMANTIC_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"e[-_]?mail", re.IGNORECASE), "test@example.com"),
    (
        re.compile(r"(^url$|_url$|^uri$|_uri$|^link$|_link$|^href$)", re.IGNORECASE),
        "https://example.com/resource",
    ),
    (
        re.compile(r"(^id$|_id$|^uuid$|_uuid$)", re.IGNORECASE),
        "550e8400-e29b-41d4-a716-446655440000",
    ),
    (re.compile(r"(^name$|_name$|^first.?name|^last.?name)", re.IGNORECASE), "test_user"),
    (re.compile(r"(^phone$|_phone$|^tel$|_tel$)", re.IGNORECASE), "+12025551234"),
    (
        re.compile(r"(^date$|_date$|^created|^updated|_at$|^timestamp)", re.IGNORECASE),
        datetime.now(tz=timezone.utc).isoformat(),
    ),
    (re.compile(r"(^password$|_password$|^passwd$|^secret$)", re.IGNORECASE), "TestP@ss1234"),
    (re.compile(r"(^path$|_path$|^file$|_file$|^filename$)", re.IGNORECASE), "/tmp/test-file.txt"),
    (re.compile(r"(^host$|_host$|^hostname$|^server$)", re.IGNORECASE), "example.com"),
    (re.compile(r"(^port$|_port$)", re.IGNORECASE), "8080"),
    (re.compile(r"(^ip$|_ip$|^ip.?addr)", re.IGNORECASE), "192.0.2.1"),
    (re.compile(r"(^token$|_token$|^api.?key$|^auth)", re.IGNORECASE), "sk-test-token-1234567890"),
    (
        re.compile(
            r"(^description$|_description$|^desc$|^summary$|^body$|^content$|^text$|^message$)",
            re.IGNORECASE,
        ),
        "This is a test description for validation purposes.",
    ),
    (re.compile(r"(^count$|_count$|^total$|_total$|^num$|_num$|^amount$)", re.IGNORECASE), "10"),
    (re.compile(r"(^page$|_page$|^offset$|_offset$)", re.IGNORECASE), "1"),
    (re.compile(r"(^limit$|_limit$|^size$|_size$|^per.?page)", re.IGNORECASE), "25"),
    (re.compile(r"(^status$|_status$|^state$|_state$)", re.IGNORECASE), "active"),
    (re.compile(r"(^type$|_type$|^kind$|_kind$|^category$)", re.IGNORECASE), "default"),
    (re.compile(r"(^color$|_color$|^colour$)", re.IGNORECASE), "#ff5733"),
    (re.compile(r"(^tag$|_tag$|^label$|_label$)", re.IGNORECASE), "test-label"),
    (re.compile(r"(^lang$|_lang$|^language$|^locale$)", re.IGNORECASE), "en-US"),
    (re.compile(r"(^country$|_country$|^region$)", re.IGNORECASE), "US"),
    (re.compile(r"(^currency$|_currency$)", re.IGNORECASE), "USD"),
    (re.compile(r"(^zip$|_zip$|^postal)", re.IGNORECASE), "10001"),
]

# Semantic fuzz payloads — injection values tailored to parameter semantics.
_SEMANTIC_FUZZ: list[tuple[re.Pattern[str], list[tuple[str, str, str]]]] = [
    # (pattern, [(value, label, category), ...])
    (
        re.compile(r"e[-_]?mail", re.IGNORECASE),
        [
            ("not-an-email", "invalid_email_no_at", "semantic_email"),
            ("test@", "invalid_email_no_domain", "semantic_email"),
            ("@example.com", "invalid_email_no_local", "semantic_email"),
            ("test@example..com", "invalid_email_double_dot", "semantic_email"),
        ],
    ),
    (
        re.compile(r"(^url$|_url$|^uri$|_uri$|^link$|_link$|^href$)", re.IGNORECASE),
        [
            ("not-a-url", "invalid_url_no_scheme", "semantic_url"),
            ("ftp://evil.com", "unexpected_scheme_ftp", "semantic_url"),
            ("http://localhost:22", "ssrf_localhost", "semantic_url"),
            ("http://169.254.169.254/", "ssrf_metadata", "semantic_url"),
        ],
    ),
    (
        re.compile(r"(^id$|_id$|^uuid$|_uuid$)", re.IGNORECASE),
        [
            ("not-a-uuid", "invalid_uuid_format", "semantic_id"),
            ("0", "zero_id", "semantic_id"),
            ("-1", "negative_id", "semantic_id"),
            ("' OR 1=1--", "id_sql_injection", "semantic_id"),
        ],
    ),
    (
        re.compile(r"(^path$|_path$|^file$|_file$|^filename$)", re.IGNORECASE),
        [
            ("../../../etc/shadow", "path_traversal_shadow", "semantic_path"),
            ("/dev/null", "path_dev_null", "semantic_path"),
            ("C:\\Windows\\System32\\config\\SAM", "path_windows_sam", "semantic_path"),
            ("file:///etc/passwd", "path_file_proto", "semantic_path"),
        ],
    ),
    (
        re.compile(r"(^token$|_token$|^api.?key$|^auth)", re.IGNORECASE),
        [
            ("", "empty_token", "semantic_auth"),
            ("invalid-token", "invalid_token", "semantic_auth"),
            ("null", "null_string_token", "semantic_auth"),
        ],
    ),
]


@dataclass(frozen=True)
class BoundaryValue:
    """A named boundary value for a parameter."""

    value: Any
    label: str


@dataclass(frozen=True)
class EmptyValue:
    """A named empty/zero value for a parameter."""

    value: Any
    label: str


class ValueGenerator:
    """Generates concrete values from JSON Schema constraints.

    Provides methods for valid values, wrong types, boundary violations,
    and empty values. Used by both schema and fuzz generators.
    """

    def valid_value(self, param: ParamInfo) -> Any:
        """Generate a single valid value for this parameter.

        Respects enum constraints, min/max bounds, type, and parameter name semantics.
        """
        if param.enum_values:
            return param.enum_values[0]

        if param.default is not None:
            return param.default

        match param.schema_type:
            case "string":
                fmt = param.constraints.get("format") or param.raw_schema.get("format")
                if fmt and fmt in _FORMAT_EXAMPLES:
                    return _FORMAT_EXAMPLES[fmt]
                semantic = _semantic_value(param.name)
                if semantic is not None:
                    return semantic
                min_len = param.constraints.get("minLength", 0)
                return "a" * max(min_len, 4) if min_len > 0 else "test_value"
            case "integer":
                lo = param.constraints.get("minimum", 0)
                hi = param.constraints.get("maximum", 100)
                return (lo + hi) // 2
            case "number":
                lo = param.constraints.get("minimum", 0.0)
                hi = param.constraints.get("maximum", 100.0)
                return round((lo + hi) / 2, 2)
            case "boolean":
                return True
            case "array":
                item_schema = param.raw_schema.get("items", {})
                return [self._valid_for_schema(item_schema)]
            case "object":
                return self._valid_for_object(param.raw_schema)
            case _:
                return "test"

    def valid_values_full(self, param: ParamInfo) -> Any:
        """Generate a valid value, preferring richer content for 'full' inputs."""
        if param.enum_values and len(param.enum_values) > 1:
            return param.enum_values[1]
        return self.valid_value(param)

    def wrong_types(self, param: ParamInfo) -> list[tuple[str, Any]]:
        """Generate values of wrong types for this parameter."""
        all_types: dict[str, Any] = {
            "string": "wrong_string",
            "integer": 42,
            "number": 3.14,
            "boolean": True,
            "array": [1, 2, 3],
            "object": {"key": "value"},
        }
        return [
            (type_name, val)
            for type_name, val in all_types.items()
            if type_name != param.schema_type
        ]

    def valid_boundaries(self, param: ParamInfo) -> list[BoundaryValue]:
        """Generate values AT valid boundaries (inside the valid range)."""
        boundaries: list[BoundaryValue] = []

        if param.schema_type in ("integer", "number"):
            if "minimum" in param.constraints:
                boundaries.append(BoundaryValue(param.constraints["minimum"], "at_minimum"))
            if "maximum" in param.constraints:
                boundaries.append(BoundaryValue(param.constraints["maximum"], "at_maximum"))
            if "exclusiveMinimum" in param.constraints:
                ex_min = param.constraints["exclusiveMinimum"]
                step = 1 if param.schema_type == "integer" else 0.01
                boundaries.append(BoundaryValue(ex_min + step, "just_above_exclusive_min"))
            if "exclusiveMaximum" in param.constraints:
                ex_max = param.constraints["exclusiveMaximum"]
                step = 1 if param.schema_type == "integer" else 0.01
                boundaries.append(BoundaryValue(ex_max - step, "just_below_exclusive_max"))

        if param.schema_type == "string":
            if "minLength" in param.constraints:
                ml = param.constraints["minLength"]
                boundaries.append(BoundaryValue("a" * ml, "at_minLength"))
            if "maxLength" in param.constraints:
                ml = param.constraints["maxLength"]
                boundaries.append(BoundaryValue("a" * ml, "at_maxLength"))

        if param.schema_type == "array" and "minItems" in param.constraints:
            mi = param.constraints["minItems"]
            item_schema = param.raw_schema.get("items", {})
            boundaries.append(
                BoundaryValue(
                    [self._valid_for_schema(item_schema)] * mi,
                    "at_minItems",
                )
            )

        return boundaries

    def boundary_violations(self, param: ParamInfo) -> list[BoundaryValue]:
        """Generate values OUTSIDE valid boundaries (invalid inputs)."""
        violations: list[BoundaryValue] = []

        if param.schema_type in ("integer", "number"):
            if "minimum" in param.constraints:
                m = param.constraints["minimum"]
                violations.append(BoundaryValue(m - 1, "below_minimum"))
            if "maximum" in param.constraints:
                m = param.constraints["maximum"]
                violations.append(BoundaryValue(m + 1, "above_maximum"))
            if "exclusiveMinimum" in param.constraints:
                ex_min = param.constraints["exclusiveMinimum"]
                violations.append(BoundaryValue(ex_min, "at_exclusive_minimum"))
            if "exclusiveMaximum" in param.constraints:
                ex_max = param.constraints["exclusiveMaximum"]
                violations.append(BoundaryValue(ex_max, "at_exclusive_maximum"))
            violations.append(BoundaryValue(2**53, "huge_number"))
            violations.append(BoundaryValue(-(2**53), "huge_negative"))

        if param.schema_type == "string":
            if "minLength" in param.constraints:
                m = param.constraints["minLength"]
                if m > 0:
                    violations.append(BoundaryValue("a" * (m - 1), "below_minLength"))
            if "maxLength" in param.constraints:
                m = param.constraints["maxLength"]
                violations.append(BoundaryValue("a" * (m + 1), "above_maxLength"))
            violations.append(BoundaryValue("a" * 10000, "very_long_string"))

        if param.schema_type == "array":
            if "minItems" in param.constraints:
                violations.append(BoundaryValue([], "below_minItems"))
            if "maxItems" in param.constraints:
                m = param.constraints["maxItems"]
                item_schema = param.raw_schema.get("items", {})
                violations.append(
                    BoundaryValue(
                        [self._valid_for_schema(item_schema)] * (m + 1),
                        "above_maxItems",
                    )
                )

        return violations

    def empty_values(self, param: ParamInfo) -> list[EmptyValue]:
        """Generate empty/zero values for this parameter."""
        match param.schema_type:
            case "string":
                return [EmptyValue("", "empty_string")]
            case "integer":
                return [EmptyValue(0, "zero")]
            case "number":
                return [EmptyValue(0.0, "zero_float")]
            case "boolean":
                return []
            case "array":
                return [EmptyValue([], "empty_array")]
            case "object":
                return [EmptyValue({}, "empty_object")]
        return []

    def _valid_for_schema(self, schema: dict[str, Any]) -> Any:
        """Recursively generate a valid value for a nested schema."""
        schema_type = schema.get("type", "string")
        if isinstance(schema_type, list):
            schema_type = schema_type[0] if schema_type else "string"

        match schema_type:
            case "string":
                fmt = schema.get("format")
                if fmt and fmt in _FORMAT_EXAMPLES:
                    return _FORMAT_EXAMPLES[fmt]
                return "test"
            case "integer":
                return 1
            case "number":
                return 1.0
            case "boolean":
                return True
            case "array":
                item_schema = schema.get("items", {})
                return [self._valid_for_schema(item_schema)]
            case "object":
                return self._valid_for_object(schema)
            case _:
                return "test"

    def _valid_for_object(self, schema: dict[str, Any]) -> dict[str, Any]:
        """Generate a valid object matching the schema's properties."""
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        result: dict[str, Any] = {}

        for prop_name, prop_schema in properties.items():
            if prop_name in required or len(properties) <= 3:
                result[prop_name] = self._valid_for_schema(prop_schema)

        return result

    def semantic_fuzz_payloads(self, param: ParamInfo) -> list[tuple[str, str, str]]:
        """Return semantic fuzz payloads matching the parameter name.

        Returns list of (value, label, category) tuples.
        """
        for pattern, payloads in _SEMANTIC_FUZZ:
            if pattern.search(param.name):
                return payloads
        return []


def _semantic_value(name: str) -> str | None:
    """Return a contextually appropriate value based on parameter name."""
    for pattern, value in _SEMANTIC_PATTERNS:
        if pattern.search(name):
            return value
    return None
