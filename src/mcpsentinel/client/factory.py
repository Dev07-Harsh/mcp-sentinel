"""MCP client transport factory.

Creates the appropriate transport context manager based on config.
Both stdio and SSE transports return the same (read_stream, write_stream)
pair, enabling a unified ClientSession interface downstream.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from mcp import StdioServerParameters
from mcp.client.stdio import stdio_client

from mcpsentinel.errors import ConfigError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from typing import Any

    from mcpsentinel.config.models import ServerConfig

logger = logging.getLogger(__name__)


@asynccontextmanager
async def create_transport(config: ServerConfig) -> AsyncIterator[tuple[Any, Any]]:
    """Create an MCP transport connection from server config.

    Args:
        config: Server connection settings.

    Yields:
        Tuple of (read_stream, write_stream) for use with ClientSession.

    Raises:
        ConfigError: If transport type is unsupported or SSE URL is missing.
        ServerStartupError: If the server process fails to start.
    """
    if config.transport.value == "stdio":
        logger.info(
            "Creating stdio transport: command='%s', args=%s",
            config.command,
            config.args,
        )
        params = StdioServerParameters(
            command=config.command,
            args=config.args,
            env=config.env,
        )
        async with stdio_client(params) as streams:
            yield streams

    elif config.transport.value == "sse":
        if not config.url:
            raise ConfigError(
                "SSE transport requires a URL.\n"
                "Fix: Set 'url' in server config, e.g. url = 'http://localhost:8000/sse'"
            )
        logger.info("Creating SSE transport: url='%s'", config.url)
        from mcp.client.sse import sse_client

        async with sse_client(config.url) as streams:
            yield streams

    elif config.transport.value == "streamable-http":
        if not config.url:
            raise ConfigError(
                "Streamable HTTP transport requires a URL.\n"
                "Fix: Set 'url' in server config, e.g. url = 'http://localhost:8000/mcp'"
            )
        logger.info("Creating Streamable HTTP transport: url='%s'", config.url)
        from mcp.client.streamable_http import streamablehttp_client

        async with streamablehttp_client(config.url) as (
            read_stream,
            write_stream,
            _get_session_id,
        ):
            yield (read_stream, write_stream)

    else:
        raise ConfigError(f"Unsupported transport: {config.transport}")
