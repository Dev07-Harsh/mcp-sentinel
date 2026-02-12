"""The `mcpsentinel discover` command — list tools on an MCP server."""

from __future__ import annotations

import asyncio
import logging
import shlex
from typing import TYPE_CHECKING, Annotated

import typer
from rich.console import Console
from rich.table import Table

from mcpsentinel.client.session import open_mcp_session
from mcpsentinel.config.models import ServerConfig
from mcpsentinel.discovery.analyzer import ToolAnalyzer
from mcpsentinel.errors import MCPSentinelError
from mcpsentinel.models.enums import ExitCode, Transport

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ToolInfo

logger = logging.getLogger(__name__)

console = Console(stderr=True)


def discover(
    server_command: Annotated[
        str,
        typer.Argument(help="Command to start the MCP server, e.g. 'python my_server.py'"),
    ],
    transport: Annotated[
        str | None,
        typer.Option(
            "--transport",
            "-t",
            help="Transport type: stdio, sse, or streamable-http (auto-detected if omitted)",
        ),
    ] = None,
    timeout: Annotated[
        int,
        typer.Option("--timeout", help="Connection timeout in seconds"),
    ] = 30,
) -> None:
    """Discover and list all tools available on an MCP server."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    if transport is None:
        cmd = server_command.strip()
        if cmd.startswith(("http://", "https://")):
            transport = "sse" if cmd.endswith("/sse") or "/sse" in cmd else "streamable-http"
        else:
            transport = "stdio"

    transport_enum = Transport(transport)

    if transport_enum in (Transport.SSE, Transport.STREAMABLE_HTTP):
        server_config = ServerConfig(
            command="",
            url=server_command.strip(),
            transport=transport_enum,
            startup_timeout=timeout,
        )
    else:
        parts = shlex.split(server_command)
        server_config = ServerConfig(
            command=parts[0],
            args=parts[1:] if len(parts) > 1 else [],
            transport=transport_enum,
            startup_timeout=timeout,
        )

    try:
        tools = asyncio.run(_discover_tools(server_config))
    except MCPSentinelError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=ExitCode.CONFIG_ERROR) from exc

    if not tools:
        console.print("[yellow]No tools found on the server.[/yellow]")
        raise typer.Exit(code=ExitCode.NO_TOOLS)

    table = Table(title="MCP Server Tools", show_lines=True)
    table.add_column("Tool Name", style="cyan", no_wrap=True)
    table.add_column("Description", style="white")
    table.add_column("Parameters", style="green")

    for tool in tools:
        param_list = ", ".join(
            f"{p.name}: {p.schema_type}" + (" (required)" if p.required else "")
            for p in tool.params
        )
        table.add_row(tool.name, tool.description or "(no description)", param_list or "(none)")

    output = Console()
    output.print(table)
    output.print(f"\n[bold]{len(tools)} tool(s) discovered.[/bold]")


async def _discover_tools(server_config: ServerConfig) -> list[ToolInfo]:
    """Connect to server and discover tools."""

    analyzer = ToolAnalyzer()
    async with open_mcp_session(server_config) as ctx:
        tools: list[ToolInfo] = await analyzer.analyze(ctx.session)
    return tools
