"""Enumerations used throughout MCPSentinel."""

from __future__ import annotations

from enum import Enum, IntEnum


class TestMode(str, Enum):
    """Testing mode that generated a test case."""

    SCHEMA = "schema"
    FUZZ = "fuzz"


class TestStatus(str, Enum):
    """Outcome of a single test case execution."""

    PASSED = "passed"
    FAILED = "failed"
    ERRORED = "errored"
    SKIPPED = "skipped"


class FailureCategory(str, Enum):
    """Classification of why a test failed."""

    SCHEMA_VALIDATION = "schema_validation_failure"
    RUNTIME_ERROR = "runtime_execution_error"
    IMPROPER_ERROR_HANDLING = "improper_error_handling"
    ROBUSTNESS_WEAKNESS = "robustness_weakness"
    TIMEOUT = "timeout"
    CRASH = "server_crash"
    CONNECTION_ERROR = "connection_error"


class Transport(str, Enum):
    """MCP transport type."""

    STDIO = "stdio"
    SSE = "sse"
    STREAMABLE_HTTP = "streamable-http"


class Severity(str, Enum):
    """Severity level of a check result."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ExitCode(IntEnum):
    """CLI exit codes."""

    SUCCESS = 0
    TESTS_FAILED = 1
    CONFIG_ERROR = 2
    NO_TOOLS = 3
