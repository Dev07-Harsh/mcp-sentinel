"""Configuration loader — merges defaults, TOML file, and CLI overrides."""

from __future__ import annotations

import logging
import shlex
from pathlib import Path
from typing import Any

from mcpsentinel.config.models import (
    ExecutionConfig,
    FuzzModeConfig,
    MCPSentinelConfig,
    ReportingConfig,
    SchemaModeConfig,
    ServerConfig,
)
from mcpsentinel.errors import ConfigError
from mcpsentinel.models.enums import TestMode, Transport

logger = logging.getLogger(__name__)


def load_config(
    server_command: str,
    transport: str = "stdio",
    modes: list[TestMode] | None = None,
    config_path: Path | None = None,
    output_dir: Path = Path("./reports"),
    formats: list[str] | None = None,
    tools_pattern: str | None = None,
    exclude_pattern: str | None = None,
    fuzz_seed: int | None = None,
    timeout: int = 30,
    verbose: bool = False,
    quiet: bool = False,
    concurrency: int = 1,
    rate_limit_ms: int = 0,
) -> MCPSentinelConfig:
    """Build MCPSentinelConfig from file + CLI overrides.

    Args:
        server_command: Shell command to start the server.
        transport: Transport type string ("stdio" or "sse").
        modes: Active test modes.
        config_path: Path to mcpsentinel.toml (optional).
        output_dir: Directory for report output.
        formats: Report format list.
        tools_pattern: Glob pattern to include tools.
        exclude_pattern: Glob pattern to exclude tools.
        fuzz_seed: Random seed for fuzz mode.
        timeout: Timeout per tool call in seconds.
        verbose: Enable verbose output.
        quiet: Suppress terminal output.

    Returns:
        Fully resolved MCPSentinelConfig.

    Raises:
        ConfigError: If configuration is invalid.
    """
    resolved_config_path = config_path or _discover_config()
    file_config = _load_toml(resolved_config_path) if resolved_config_path else {}
    merged = _merge_configs(file_config, locals())

    try:
        transport_enum = Transport(transport.lower())
    except ValueError as exc:
        valid = ", ".join(t.value for t in Transport)
        raise ConfigError(f"Unknown transport '{transport}'. Valid options: {valid}") from exc

    if transport_enum in (Transport.SSE, Transport.STREAMABLE_HTTP):
        server_config = ServerConfig(
            command="",
            transport=transport_enum,
            url=server_command.strip(),
            env=merged.get("env"),
            startup_timeout=merged.get("startup_timeout", timeout),
        )
    else:
        parts = shlex.split(server_command)
        if not parts:
            raise ConfigError("Server command cannot be empty.")
        server_config = ServerConfig(
            command=parts[0],
            args=parts[1:] if len(parts) > 1 else [],
            transport=transport_enum,
            url=merged.get("url"),
            env=merged.get("env"),
            startup_timeout=merged.get("startup_timeout", timeout),
        )

    resolved_modes = modes or [TestMode.SCHEMA, TestMode.FUZZ]

    schema_mode = SchemaModeConfig(
        enabled=TestMode.SCHEMA in resolved_modes,
    )

    fuzz_mode = FuzzModeConfig(
        enabled=TestMode.FUZZ in resolved_modes,
        seed=fuzz_seed or merged.get("fuzz_seed"),
    )

    execution = ExecutionConfig(
        timeout_per_tool=timeout,
        tools_pattern=tools_pattern or merged.get("tools_pattern"),
        exclude_pattern=exclude_pattern or merged.get("exclude_pattern"),
        concurrency=concurrency or merged.get("concurrency", 1),
        rate_limit_ms=rate_limit_ms or merged.get("rate_limit_ms", 0),
    )

    reporting = ReportingConfig(
        formats=formats or merged.get("formats", ["terminal"]),
        output_dir=output_dir,
        verbose=verbose,
        quiet=quiet,
    )

    config = MCPSentinelConfig(
        server=server_config,
        modes=resolved_modes,
        schema_mode=schema_mode,
        fuzz_mode=fuzz_mode,
        execution=execution,
        reporting=reporting,
    )

    logger.info("Configuration loaded: modes=%s, transport=%s", resolved_modes, transport_enum)
    return config


def _discover_config() -> Path | None:
    """Auto-discover mcpsentinel.toml in the current directory."""
    for name in ("mcpsentinel.toml", ".mcpsentinel.toml"):
        candidate = Path(name)
        if candidate.exists():
            logger.info("Auto-discovered config file: %s", candidate)
            return candidate
    return None


def _load_toml(path: Path) -> dict[str, Any]:
    """Load and parse a TOML configuration file."""
    if not path.exists():
        raise ConfigError(
            f"Config file not found: {path}\n"
            f"Fix: Run 'mcpsentinel init' to create a default config file."
        )

    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib

    try:
        with path.open("rb") as f:
            data: dict[str, Any] = tomllib.load(f)
            return data
    except Exception as exc:
        raise ConfigError(
            f"Cannot parse config file '{path}': {exc}\nFix: Ensure the file is valid TOML."
        ) from exc


def _merge_configs(file_config: dict[str, Any], cli_args: dict[str, Any]) -> dict[str, Any]:
    """Merge file-based config with CLI overrides.

    CLI values take precedence over file values.
    Only non-None CLI values override.
    """
    merged: dict[str, Any] = {}

    for section in file_config.values():
        if isinstance(section, dict):
            merged.update(section)

    for key, value in cli_args.items():
        if value is not None and key not in ("config_path", "server_command"):
            merged[key] = value

    return merged
