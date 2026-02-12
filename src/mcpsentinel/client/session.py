"""MCP session management with connection lifecycle, retry, and timeout handling."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from mcp import ClientSession

from mcpsentinel.client.factory import create_transport
from mcpsentinel.errors import InitializationError, ServerCrashError, ServerStartupError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from mcpsentinel.config.models import ServerConfig

logger = logging.getLogger(__name__)


@dataclass
class MCPSessionContext:
    """Wrapper around ClientSession that carries server metadata.

    Provides direct access to the underlying session for MCP calls,
    plus the server_info extracted during initialization.
    """

    session: ClientSession
    server_info: dict[str, Any] = field(default_factory=dict)


@asynccontextmanager
async def open_mcp_session(config: ServerConfig) -> AsyncIterator[MCPSessionContext]:
    """Open a fully initialized MCP session.

    Handles the full lifecycle: transport creation → session handshake → yield
    → cleanup. Wraps all failure modes into MCPSentinel error types.

    Args:
        config: Server connection settings.

    Yields:
        MCPSessionContext with the initialized session and server info.

    Raises:
        ServerStartupError: If the server process can't be started.
        InitializationError: If the MCP handshake fails or times out.
        ServerCrashError: If the server dies during session setup.
    """
    try:
        async with (
            create_transport(config) as (read_stream, write_stream),
            ClientSession(read_stream, write_stream) as session,
        ):
            try:
                init_result = await asyncio.wait_for(
                    session.initialize(),
                    timeout=config.startup_timeout,
                )
            except asyncio.TimeoutError as exc:
                raise InitializationError(
                    f"Server did not respond to initialize within "
                    f"{config.startup_timeout}s.\n"
                    f"Fix: Increase startup_timeout or check that the server "
                    f"starts quickly."
                ) from exc

            server_info = _extract_server_info(init_result)
            logger.info(
                "MCP session initialized: server='%s', version='%s'",
                server_info.get("server_name", "unknown"),
                server_info.get("server_version", "unknown"),
            )

            yield MCPSessionContext(session=session, server_info=server_info)

    except (InitializationError, ServerStartupError, ServerCrashError):
        raise
    except FileNotFoundError as exc:
        raise ServerStartupError(
            command=f"{config.command} {' '.join(config.args)}",
            stderr=f"Command not found: {exc}",
        ) from exc
    except PermissionError as exc:
        raise ServerStartupError(
            command=f"{config.command} {' '.join(config.args)}",
            stderr=f"Permission denied: {exc}",
        ) from exc
    except (BrokenPipeError, ConnectionResetError, EOFError) as exc:
        raise ServerCrashError(
            command=f"{config.command} {' '.join(config.args)}",
        ) from exc


def _extract_server_info(init_result: Any) -> dict[str, Any]:
    """Extract server metadata from the initialize response."""
    server_info = getattr(init_result, "serverInfo", None)
    return {
        "server_name": getattr(server_info, "name", "unknown") if server_info else "unknown",
        "server_version": getattr(server_info, "version", "unknown") if server_info else "unknown",
        "protocol_version": getattr(init_result, "protocolVersion", "unknown"),
        "capabilities": str(getattr(init_result, "capabilities", {})),
    }
