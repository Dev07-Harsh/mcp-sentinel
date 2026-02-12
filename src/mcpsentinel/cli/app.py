"""MCPSentinel CLI — top-level Typer application."""

from __future__ import annotations

import sys
from typing import Annotated

import typer

from mcpsentinel import __version__
from mcpsentinel.cli.discover_cmd import discover
from mcpsentinel.cli.init_cmd import init
from mcpsentinel.cli.run_cmd import run

# Subcommands and flags that Typer handles directly.
# Anything NOT in this set is treated as a server command → implicit "run".
_KNOWN_ARGS = frozenset(
    {
        "run",
        "discover",
        "init",
        "--help",
        "-h",
        "--version",
        "-V",
    }
)


def _is_default_invocation(args: list[str]) -> bool:
    """Return True if the CLI args look like a bare server command (no subcommand)."""
    if not args:
        return False
    return args[0] not in _KNOWN_ARGS


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"mcpsentinel {__version__}")
        raise typer.Exit()


app = typer.Typer(
    name="mcpsentinel",
    help="Automated testing framework for MCP (Model Context Protocol) servers.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            help="Show version and exit",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """MCPSentinel — Automated testing framework for MCP servers."""


app.command()(run)
app.command()(discover)
app.command()(init)


def cli() -> None:
    """Entry point that supports implicit ``run`` subcommand.

    ``mcpsentinel "python server.py"`` becomes ``mcpsentinel run "python server.py"``
    while ``mcpsentinel init`` / ``mcpsentinel --help`` pass through unchanged.
    """
    if _is_default_invocation(sys.argv[1:]):
        sys.argv.insert(1, "run")
    app()
