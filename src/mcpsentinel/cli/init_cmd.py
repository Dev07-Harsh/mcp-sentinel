"""The `mcpsentinel init` command — generate a default config file."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

console = Console(stderr=True)

DEFAULT_CONFIG = """\
# MCPSentinel Configuration
# See https://github.com/Dev07-Harsh/mcp-sentinel for full documentation.

[server]
command = "python"
args = ["my_server.py"]
transport = "stdio"                   # "stdio" or "sse"
# url = "http://localhost:8000/sse"   # only for SSE transport
startup_timeout = 30

[modes]
schema = true
fuzz = true

[fuzz]
seed = 42                             # set for reproducible runs

[execution]
timeout_per_tool = 30                 # seconds per tool call
# tools = "search_*"                  # glob to include specific tools
# exclude = "internal_*"             # glob to exclude tools

[reporting]
formats = ["terminal", "json"]        # terminal, json, html, junit
output_dir = "./reports"
verbose = false
quiet = false
"""


def init(
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Overwrite existing config file"),
    ] = False,
) -> None:
    """Create a default mcpsentinel.toml configuration file."""
    target = Path("mcpsentinel.toml")

    if target.exists() and not force:
        console.print(f"[yellow]{target} already exists. Use --force to overwrite.[/yellow]")
        raise typer.Exit(code=1)

    target.write_text(DEFAULT_CONFIG)
    action = "Overwrote" if target.exists() and force else "Created"
    console.print(f"[green]{action} {target}[/green] — edit it with your server details.")
