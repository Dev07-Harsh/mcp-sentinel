"""The `mcpsentinel run` command — main test execution entry point."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from rich.console import Console

from mcpsentinel import __version__
from mcpsentinel.config.loader import load_config
from mcpsentinel.errors import MCPSentinelError
from mcpsentinel.execution.runner import TestRunner
from mcpsentinel.models.enums import ExitCode, TestMode
from mcpsentinel.reporting.orchestrator import render_reports

if TYPE_CHECKING:
    from mcpsentinel.models.report import TestReport

logger = logging.getLogger(__name__)

console = Console(stderr=True)

_WATCH_EXTENSIONS = frozenset({".py", ".toml", ".yaml", ".yml", ".json"})
_FAILURES_FILE = ".mcpsentinel-failures"


def run(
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
    mode: Annotated[
        list[str] | None,
        typer.Option("--mode", "-m", help="Test modes to run: schema, fuzz"),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Path to mcpsentinel.toml config file"),
    ] = None,
    output_format: Annotated[
        list[str] | None,
        typer.Option("--format", "-f", help="Output formats: terminal, json, html, junit"),
    ] = None,
    output_dir: Annotated[
        Path,
        typer.Option("--output-dir", "-o", help="Directory for report files"),
    ] = Path("./reports"),
    tools: Annotated[
        str | None,
        typer.Option("--tools", help="Glob pattern to include tools, e.g. 'search_*'"),
    ] = None,
    exclude: Annotated[
        str | None,
        typer.Option("--exclude", help="Glob pattern to exclude tools, e.g. 'internal_*'"),
    ] = None,
    fuzz_seed: Annotated[
        int | None,
        typer.Option("--fuzz-seed", help="Random seed for reproducible fuzz tests"),
    ] = None,
    timeout: Annotated[
        int,
        typer.Option("--timeout", help="Timeout per tool call in seconds"),
    ] = 30,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show all call logs in real-time"),
    ] = False,
    quiet: Annotated[
        bool,
        typer.Option("--quiet", "-q", help="Suppress terminal output, only write report files"),
    ] = False,
    no_color: Annotated[
        bool,
        typer.Option("--no-color", help="Disable colored terminal output"),
    ] = False,
    watch: Annotated[
        bool,
        typer.Option("--watch", "-w", help="Watch for file changes and re-run tests automatically"),
    ] = False,
    watch_path: Annotated[
        Path,
        typer.Option("--watch-path", help="Directory to watch for changes (default: current dir)"),
    ] = Path(),
    retry_failed: Annotated[
        bool,
        typer.Option("--retry-failed", help="Re-run only previously failed test cases"),
    ] = False,
    concurrency: Annotated[
        int,
        typer.Option("--concurrency", help="Number of concurrent test executions (1 = sequential)"),
    ] = 1,
    rate_limit: Annotated[
        int,
        typer.Option(
            "--rate-limit", help="Minimum delay in ms between test executions (0 = no limit)"
        ),
    ] = 0,
) -> None:
    """Run tests against an MCP server."""
    _setup_logging(verbose=verbose, quiet=quiet)

    if no_color:
        console.no_color = True

    modes = _parse_modes(mode)
    formats = output_format or ["terminal"]

    transport_was_auto = transport is None
    if transport_was_auto:
        transport = _detect_transport(server_command)

    assert transport is not None  # always set after auto-detection

    if not quiet:
        _print_banner(
            server_command=server_command,
            transport=transport,
            transport_auto=transport_was_auto,
            modes=modes,
            formats=formats,
            timeout=timeout,
            concurrency=concurrency,
            rate_limit=rate_limit,
        )

    failed_ids: set[str] | None = None
    if retry_failed:
        failed_ids = _load_failed_ids(output_dir)
        if failed_ids is None:
            console.print("[yellow]No previous failures found. Running full test suite.[/yellow]")
        else:
            console.print(
                f"[bright_cyan]Retrying {len(failed_ids)} previously failed test(s).[/bright_cyan]"
            )

    if watch:
        _run_watch_loop(
            server_command=server_command,
            transport=transport,
            modes=modes,
            config=config,
            output_dir=output_dir,
            formats=formats,
            tools=tools,
            exclude=exclude,
            fuzz_seed=fuzz_seed,
            timeout=timeout,
            verbose=verbose,
            quiet=quiet,
            watch_path=watch_path,
            retry_ids=failed_ids,
            concurrency=concurrency,
            rate_limit_ms=rate_limit,
        )
    else:
        exit_code = _run_once(
            server_command=server_command,
            transport=transport,
            modes=modes,
            config=config,
            output_dir=output_dir,
            formats=formats,
            tools=tools,
            exclude=exclude,
            fuzz_seed=fuzz_seed,
            timeout=timeout,
            verbose=verbose,
            quiet=quiet,
            retry_ids=failed_ids,
            concurrency=concurrency,
            rate_limit_ms=rate_limit,
        )
        if exit_code != 0:
            raise typer.Exit(code=exit_code)


def _run_once(
    *,
    server_command: str,
    transport: str,
    modes: list[TestMode],
    config: Path | None,
    output_dir: Path,
    formats: list[str],
    tools: str | None,
    exclude: str | None,
    fuzz_seed: int | None,
    timeout: int,
    verbose: bool,
    quiet: bool,
    retry_ids: set[str] | None = None,
    concurrency: int = 1,
    rate_limit_ms: int = 0,
) -> int:
    """Execute a single test run. Returns exit code."""
    try:
        forge_config = load_config(
            server_command=server_command,
            transport=transport,
            modes=modes,
            config_path=config,
            output_dir=output_dir,
            formats=formats,
            tools_pattern=tools,
            exclude_pattern=exclude,
            fuzz_seed=fuzz_seed,
            timeout=timeout,
            verbose=verbose,
            quiet=quiet,
            concurrency=concurrency,
            rate_limit_ms=rate_limit_ms,
        )
    except MCPSentinelError as exc:
        console.print(f"[red]Configuration error:[/red] {exc}")
        return ExitCode.CONFIG_ERROR

    try:
        runner = TestRunner()
        report = asyncio.run(runner.run(forge_config, retry_ids=retry_ids))
    except MCPSentinelError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        return ExitCode.CONFIG_ERROR

    render_reports(report=report, config=forge_config)
    _save_failed_ids(report, output_dir)

    if report.summary.total_failed > 0 or report.summary.total_errored > 0:
        return ExitCode.TESTS_FAILED

    return 0


def _run_watch_loop(
    *,
    server_command: str,
    transport: str,
    modes: list[TestMode],
    config: Path | None,
    output_dir: Path,
    formats: list[str],
    tools: str | None,
    exclude: str | None,
    fuzz_seed: int | None,
    timeout: int,
    verbose: bool,
    quiet: bool,
    watch_path: Path,
    retry_ids: set[str] | None = None,
    concurrency: int = 1,
    rate_limit_ms: int = 0,
) -> None:
    """Watch for file changes and re-run tests on each change."""
    console.print(
        f"\n[bright_cyan]>>> Watch mode active[/bright_cyan] — "
        f"watching [bold]{watch_path.resolve()}[/bold] for changes\n"
        f"[dim]Press Ctrl+C to stop[/dim]\n"
    )

    snapshot = _take_snapshot(watch_path)

    # Initial run
    _run_once(
        server_command=server_command,
        transport=transport,
        modes=modes,
        config=config,
        output_dir=output_dir,
        formats=formats,
        tools=tools,
        exclude=exclude,
        fuzz_seed=fuzz_seed,
        timeout=timeout,
        verbose=verbose,
        quiet=quiet,
        retry_ids=retry_ids,
        concurrency=concurrency,
        rate_limit_ms=rate_limit_ms,
    )

    try:
        while True:
            time.sleep(2)
            new_snapshot = _take_snapshot(watch_path)
            changed = _diff_snapshots(snapshot, new_snapshot)
            if changed:
                snapshot = new_snapshot
                console.print(
                    f"\n[bright_cyan]>>> File changed:[/bright_cyan] "
                    f"[bold]{', '.join(changed[:3])}[/bold]"
                    f"{'...' if len(changed) > 3 else ''}"
                    f" — re-running tests\n"
                )
                _run_once(
                    server_command=server_command,
                    transport=transport,
                    modes=modes,
                    config=config,
                    output_dir=output_dir,
                    formats=formats,
                    tools=tools,
                    exclude=exclude,
                    fuzz_seed=fuzz_seed,
                    timeout=timeout,
                    verbose=verbose,
                    quiet=quiet,
                    retry_ids=retry_ids,
                    concurrency=concurrency,
                    rate_limit_ms=rate_limit_ms,
                )
    except KeyboardInterrupt:
        console.print("\n[bright_cyan]>>> Watch mode stopped[/bright_cyan]")


def _take_snapshot(watch_dir: Path) -> dict[str, float]:
    """Snapshot modification times for watched files."""
    snapshot: dict[str, float] = {}
    try:
        for root, _dirs, files in os.walk(watch_dir):
            root_path = Path(root)
            # Skip hidden dirs, __pycache__, .venv, node_modules, reports
            if any(
                part.startswith(".") or part in ("__pycache__", "node_modules", "reports", ".venv")
                for part in root_path.parts
            ):
                continue
            for f in files:
                if Path(f).suffix in _WATCH_EXTENSIONS:
                    fp = root_path / f
                    with contextlib.suppress(OSError):
                        snapshot[str(fp)] = fp.stat().st_mtime
    except OSError:
        pass
    return snapshot


def _diff_snapshots(old: dict[str, float], new: dict[str, float]) -> list[str]:
    """Return list of file names that changed between snapshots."""
    changed: list[str] = []
    for path, mtime in new.items():
        if path not in old or old[path] != mtime:
            changed.append(Path(path).name)
    for path in old:
        if path not in new:
            changed.append(Path(path).name + " (deleted)")
    return changed


def _parse_modes(raw: list[str] | None) -> list[TestMode]:
    """Convert CLI mode strings to TestMode enums."""
    if not raw:
        return [TestMode.SCHEMA, TestMode.FUZZ]

    modes: list[TestMode] = []
    for m in raw:
        try:
            modes.append(TestMode(m.lower()))
        except ValueError as exc:
            valid = ", ".join(e.value for e in TestMode)
            console.print(f"[red]Unknown mode '{m}'. Valid modes: {valid}[/red]")
            raise typer.Exit(code=ExitCode.CONFIG_ERROR) from exc
    return modes


def _detect_transport(server_command: str) -> str:
    """Auto-detect transport type from the server command string."""
    cmd = server_command.strip()
    if cmd.startswith(("http://", "https://")):
        if cmd.endswith("/sse") or "/sse" in cmd:
            return "sse"
        return "streamable-http"
    return "stdio"


def _print_banner(
    *,
    server_command: str,
    transport: str,
    transport_auto: bool,
    modes: list[TestMode],
    formats: list[str],
    timeout: int,
    concurrency: int,
    rate_limit: int,
) -> None:
    """Print a startup banner showing what MCPSentinel auto-detected."""
    transport_label = transport
    if transport_auto:
        transport_label += " [dim](auto-detected)[/dim]"

    mode_label = ", ".join(m.value for m in modes)
    format_label = ", ".join(formats)

    console.print(f"\n[bold bright_cyan]MCPSentinel[/bold bright_cyan] [dim]v{__version__}[/dim]\n")
    console.print(f"  [dim]Server:[/dim]     {server_command}")
    console.print(f"  [dim]Transport:[/dim]  {transport_label}")
    console.print(f"  [dim]Modes:[/dim]      {mode_label}")
    console.print(f"  [dim]Output:[/dim]     {format_label}")

    extras: list[str] = []
    if timeout != 30:
        extras.append(f"timeout={timeout}s")
    if concurrency != 1:
        extras.append(f"concurrency={concurrency}")
    if rate_limit != 0:
        extras.append(f"rate-limit={rate_limit}ms")
    if extras:
        console.print(f"  [dim]Options:[/dim]    {', '.join(extras)}")

    console.print()


def _load_failed_ids(output_dir: Path) -> set[str] | None:
    """Load previously failed test case IDs from the failures file."""
    failures_path = output_dir / _FAILURES_FILE
    if not failures_path.exists():
        return None
    try:
        data = json.loads(failures_path.read_text())
        ids = set(data.get("failed_ids", []))
        return ids if ids else None
    except (json.JSONDecodeError, OSError):
        return None


def _save_failed_ids(report: TestReport, output_dir: Path) -> None:
    """Save failed test case IDs for --retry-failed on next run."""
    from mcpsentinel.models.enums import TestStatus

    failed_ids = [
        r.test_case.id
        for r in report.all_failures
        if r.status in (TestStatus.FAILED, TestStatus.ERRORED)
    ]
    failures_path = output_dir / _FAILURES_FILE
    try:
        failures_path.parent.mkdir(parents=True, exist_ok=True)
        failures_path.write_text(json.dumps({"failed_ids": failed_ids}, indent=2))
    except OSError:
        logger.warning("Could not save failures file to %s", failures_path)


def _setup_logging(*, verbose: bool, quiet: bool) -> None:
    """Configure Python logging for the framework."""
    if quiet:
        level = logging.WARNING
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stderr,
    )
