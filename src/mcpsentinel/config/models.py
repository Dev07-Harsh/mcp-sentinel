"""Pydantic configuration models for MCPSentinel.

Configuration flows: defaults → config file → environment → CLI overrides.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from mcpsentinel.models.enums import TestMode, Transport


class ServerConfig(BaseModel):
    """MCP server connection settings."""

    model_config = ConfigDict(frozen=True)

    command: str = Field(description="Executable command, e.g. 'python'")
    args: list[str] = Field(default_factory=list, description="Command arguments")
    transport: Transport = Field(default=Transport.STDIO, description="Transport type")
    url: str | None = Field(default=None, description="SSE endpoint URL (SSE transport only)")
    env: dict[str, str] | None = Field(
        default=None,
        description="Extra environment variables for the server process",
    )
    startup_timeout: int = Field(
        default=30,
        description="Max seconds to wait for server to start and initialize",
    )


class SchemaModeConfig(BaseModel):
    """Settings for schema-based test generation."""

    model_config = ConfigDict(frozen=True)

    enabled: bool = Field(default=True, description="Whether schema mode is active")


class FuzzModeConfig(BaseModel):
    """Settings for fuzz test generation."""

    model_config = ConfigDict(frozen=True)

    enabled: bool = Field(default=True, description="Whether fuzz mode is active")
    seed: int | None = Field(
        default=None,
        description="Random seed for reproducible fuzz runs",
    )


class ExecutionConfig(BaseModel):
    """Test execution settings."""

    model_config = ConfigDict(frozen=True)

    timeout_per_tool: int = Field(
        default=30,
        description="Max seconds per individual tool call",
    )
    tools_pattern: str | None = Field(
        default=None,
        description="Glob pattern to include specific tools",
    )
    exclude_pattern: str | None = Field(
        default=None,
        description="Glob pattern to exclude specific tools",
    )
    concurrency: int = Field(
        default=1,
        description="Number of concurrent test executions (1 = sequential)",
    )
    rate_limit_ms: int = Field(
        default=0,
        description="Minimum delay in ms between test executions (0 = no limit)",
    )

    @field_validator("concurrency")
    @classmethod
    def validate_concurrency(cls, v: int) -> int:
        if v < 1:
            msg = "concurrency must be >= 1"
            raise ValueError(msg)
        return v

    @field_validator("rate_limit_ms")
    @classmethod
    def validate_rate_limit(cls, v: int) -> int:
        if v < 0:
            msg = "rate_limit_ms must be >= 0"
            raise ValueError(msg)
        return v


_VALID_FORMATS = frozenset({"terminal", "json", "html", "junit"})


class ReportingConfig(BaseModel):
    """Reporting output settings."""

    model_config = ConfigDict(frozen=True)

    formats: list[str] = Field(
        default_factory=lambda: ["terminal"],
        description="Output formats: terminal, json, html, junit",
    )
    output_dir: Path = Field(
        default=Path("./reports"),
        description="Directory for report file output",
    )
    verbose: bool = Field(default=False, description="Show all call logs in real-time")
    quiet: bool = Field(default=False, description="Suppress terminal output")

    @field_validator("formats")
    @classmethod
    def validate_formats(cls, v: list[str]) -> list[str]:
        for fmt in v:
            if fmt not in _VALID_FORMATS:
                msg = f"Unknown format '{fmt}'. Valid: {sorted(_VALID_FORMATS)}"
                raise ValueError(msg)
        return v


class MCPSentinelConfig(BaseModel):
    """Top-level MCPSentinel configuration combining all sections."""

    model_config = ConfigDict(frozen=True)

    server: ServerConfig = Field(description="Server connection settings")
    modes: list[TestMode] = Field(
        default_factory=lambda: [TestMode.SCHEMA, TestMode.FUZZ],
        description="Active test modes",
    )
    schema_mode: SchemaModeConfig = Field(
        default_factory=SchemaModeConfig,
        description="Schema mode settings",
    )
    fuzz_mode: FuzzModeConfig = Field(
        default_factory=FuzzModeConfig,
        description="Fuzz mode settings",
    )
    execution: ExecutionConfig = Field(
        default_factory=ExecutionConfig,
        description="Execution settings",
    )
    reporting: ReportingConfig = Field(
        default_factory=ReportingConfig,
        description="Reporting settings",
    )
