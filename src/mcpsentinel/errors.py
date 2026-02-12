"""MCPSentinel error hierarchy.

Every exception carries context answering: what happened, why, and what to do.
"""

from __future__ import annotations

from typing import Any


class MCPSentinelError(Exception):
    """Base for all MCPSentinel errors."""


# ── Config ───────────────────────────────────────────────────────────────────


class ConfigError(MCPSentinelError):
    """Invalid configuration file or CLI arguments."""


# ── Connection ───────────────────────────────────────────────────────────────


class MCPConnectionError(MCPSentinelError):
    """Cannot connect to the MCP server."""


class ServerStartupError(MCPConnectionError):
    """Server process failed to start."""

    def __init__(self, command: str, exit_code: int | None = None, stderr: str = "") -> None:
        self.command = command
        self.exit_code = exit_code
        self.stderr = stderr
        detail = f"exited with code {exit_code}" if exit_code is not None else "failed to launch"
        stderr_preview = stderr[:500] if stderr else "(empty)"
        super().__init__(
            f"Cannot start MCP server: '{command}' {detail}.\n"
            f"Server stderr: {stderr_preview}\n"
            f"Fix: Run '{command}' directly in your terminal to see the full error."
        )


class ServerCrashError(MCPConnectionError):
    """Server process died during testing."""

    def __init__(
        self,
        command: str,
        tool_name: str | None = None,
        last_input: dict[str, Any] | None = None,
    ) -> None:
        self.command = command
        self.tool_name = tool_name
        self.last_input = last_input
        context = f" while calling tool '{tool_name}'" if tool_name else ""
        super().__init__(
            f"MCP server crashed{context}.\n"
            f"Server command: '{command}'\n"
            f"Fix: Check the server logs for the crash cause."
        )


class InitializationError(MCPConnectionError):
    """MCP handshake (initialize) failed."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(
            f"MCP initialization handshake failed: {reason}\n"
            f"Fix: Ensure the server implements the MCP protocol correctly."
        )


# ── Discovery ────────────────────────────────────────────────────────────────


class NoToolsFoundError(MCPSentinelError):
    """Server has no tools or all tools were filtered out."""


# ── Generation ───────────────────────────────────────────────────────────────


class SchemaParseError(MCPSentinelError):
    """Cannot parse a tool's input schema."""

    def __init__(self, tool_name: str, reason: str) -> None:
        self.tool_name = tool_name
        self.reason = reason
        super().__init__(
            f"Cannot parse input schema for tool '{tool_name}': {reason}\n"
            f"Fix: Check that the tool's inputSchema is valid JSON Schema."
        )
