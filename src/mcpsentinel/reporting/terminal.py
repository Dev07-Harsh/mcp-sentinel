"""Terminal reporter — premium Rich-powered console output.

Displays a polished, color-coded report with:
- Branded header with server info
- Large pass-rate readout with progress bar
- Stat cards for key metrics
- Per-mode breakdown with inline bars
- Per-tool breakdown with visual pass/fail bars
- Failure category summary
- Detailed failures grouped by tool
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from mcpsentinel.reporting.base import BaseReporter

if TYPE_CHECKING:
    from pathlib import Path

    from mcpsentinel.models.report import TestReport, ToolReport
    from mcpsentinel.models.test_result import TestResult

logger = logging.getLogger(__name__)

# ── Colour constants ────────────────────────────────────────────────────────
PASS = "green"
FAIL = "red"
ERR = "yellow"
DIM = "dim"
ACCENT = "bright_cyan"
MUTED = "bright_black"
BRAND = "bold bright_cyan"

# Block characters for inline bar charts
BAR_PASS = "[green]━[/green]"
BAR_FAIL = "[red]━[/red]"
BAR_ERR = "[yellow]━[/yellow]"
BAR_BG = "[bright_black]─[/bright_black]"


def _bar(passed: int, failed: int, errored: int, total: int, width: int = 30) -> str:
    """Build a coloured inline bar string.  e.g. ━━━━━━━━━━━━━━━━━━━━─────"""
    if total == 0:
        return BAR_BG * width
    p = round(passed / total * width)
    f = round(failed / total * width)
    e = round(errored / total * width)
    # Correct rounding drift
    remainder = width - p - f - e
    if remainder > 0:
        p += remainder
    elif remainder < 0:
        p = max(0, p + remainder)
    return BAR_PASS * p + BAR_FAIL * f + BAR_ERR * e


def _pct_color(pct: float) -> str:
    """Return a Rich style string based on percentage."""
    if pct >= 95:
        return "bold green"
    if pct >= 80:
        return "bold yellow"
    return "bold red"


def _status_badge(tool_report: ToolReport) -> str:
    """Return a styled status badge for a tool."""
    if tool_report.failed == 0 and tool_report.errored == 0:
        return "[bold green] PASS [/bold green]"
    if tool_report.errored > 0:
        return "[bold yellow] ERR  [/bold yellow]"
    return "[bold red] FAIL [/bold red]"


class TerminalReporter(BaseReporter):
    """Renders test reports to the terminal using Rich.

    Shows:
    - Branded header with server info
    - Hero section with pass rate + key stats
    - Per-mode breakdown with progress bars
    - Per-tool breakdown with visual bars
    - Failure category summary
    - Detailed failures grouped by tool
    """

    def __init__(self, *, quiet: bool = False, verbose: bool = False) -> None:
        self._quiet = quiet
        self._verbose = verbose
        self._console = Console()

    def render(self, report: TestReport, output_dir: Path) -> Path | None:
        """Render the report to the terminal."""
        if self._quiet:
            return None

        c = self._console
        c.print()

        self._render_header(report)
        self._render_hero(report)
        self._render_mode_breakdown(report)
        self._render_tool_breakdown(report)
        self._render_failure_categories(report)
        self._render_failures(report)
        self._render_footer(report)

        return None

    # ── Header ───────────────────────────────────────────────────────────

    def _render_header(self, report: TestReport) -> None:
        server_name = report.server_info.get("server_name", "MCP Server")
        server_version = report.server_info.get("server_version", "")
        ver_str = f" v{server_version}" if server_version and server_version != "unknown" else ""

        title_text = Text()
        title_text.append("☰  MCPSentinel", style="bold bright_cyan")
        title_text.append("  Test Report", style="bold white")

        subtitle_parts = []
        subtitle_parts.append(f"Server: {server_name}{ver_str}")
        subtitle_parts.append(f"Transport: {report.transport}")
        subtitle_parts.append(f"Duration: {report.summary.duration_seconds:.1f}s")
        subtitle_parts.append(report.timestamp[:19].replace("T", " "))

        subtitle = Text(" │ ".join(subtitle_parts), style="bright_black")

        self._console.print(
            Panel(
                Group(title_text, subtitle),
                border_style="bright_cyan",
                padding=(0, 2),
            )
        )

    # ── Hero — big pass rate + stat cards ────────────────────────────────

    def _render_hero(self, report: TestReport) -> None:
        s = report.summary
        pct = s.pass_rate
        c = self._console

        # Large pass-rate display
        rate_text = Text()
        rate_text.append(f"  {pct:.1f}%", style=_pct_color(pct))
        rate_text.append("  pass rate", style="bright_black")

        c.print(rate_text)
        c.print(
            f"  {_bar(s.total_passed, s.total_failed, s.total_errored, s.total_test_cases, width=50)}"
            f"  [bright_black]{s.total_passed:,}[/bright_black]"
            f"[green]✓[/green] "
            f"[bright_black]{s.total_failed:,}[/bright_black]"
            f"[red]✗[/red] "
            f"[bright_black]{s.total_errored:,}[/bright_black]"
            f"[yellow]![/yellow]"
        )
        c.print()

        # Stat cards as a compact table
        stats = Table(box=None, show_header=False, padding=(0, 1), expand=True)
        stats.add_column(ratio=1)
        stats.add_column(ratio=1)
        stats.add_column(ratio=1)
        stats.add_column(ratio=1)
        stats.add_column(ratio=1)
        stats.add_column(ratio=1)

        stats.add_row(
            Text("TOOLS", style="bright_black"),
            Text("CASES", style="bright_black"),
            Text("PASSED", style="bright_black"),
            Text("FAILED", style="bright_black"),
            Text("ERRORED", style="bright_black"),
            Text("DURATION", style="bright_black"),
        )
        stats.add_row(
            Text(
                f"{s.total_tools_tested}/{s.total_tools_on_server}",
                style="bold white",
            ),
            Text(f"{s.total_test_cases:,}", style="bold white"),
            Text(f"{s.total_passed:,}", style="bold green"),
            Text(f"{s.total_failed:,}", style="bold red" if s.total_failed else "bold white"),
            Text(f"{s.total_errored:,}", style="bold yellow" if s.total_errored else "bold white"),
            Text(f"{s.duration_seconds:.1f}s", style="bold white"),
        )

        self._console.print(
            Panel(
                stats,
                border_style="bright_black",
                padding=(0, 1),
                title="[bright_black]Summary[/bright_black]",
                title_align="left",
            )
        )
        self._console.print()

    # ── Mode breakdown ───────────────────────────────────────────────────

    def _render_mode_breakdown(self, report: TestReport) -> None:
        if len(report.summary.mode_summaries) <= 1:
            return

        c = self._console
        c.print("[bold bright_cyan]  Modes[/bold bright_cyan]")

        for ms in report.summary.mode_summaries:
            pct = (ms.passed / ms.total * 100) if ms.total > 0 else 0
            bar = _bar(ms.passed, ms.failed, ms.errored, ms.total, width=30)
            mode_name = ms.mode.value.upper().ljust(8)

            line = Text()
            line.append(f"  {mode_name}", style="bold white")
            c.print(line, end="")
            c.print(
                f" {bar}"
                f"  [{_pct_color(pct)}]{pct:5.1f}%[/{_pct_color(pct)}]"
                f"  [bright_black]{ms.passed:,}/{ms.total:,}[/bright_black]"
                f"{'  [red]' + str(ms.failed) + ' failed[/red]' if ms.failed else ''}"
                f"{'  [yellow]' + str(ms.errored) + ' errored[/yellow]' if ms.errored else ''}"
            )

        c.print()

    # ── Per-tool breakdown ───────────────────────────────────────────────

    def _render_tool_breakdown(self, report: TestReport) -> None:
        c = self._console

        table = Table(
            title="[bold bright_cyan]Tools[/bold bright_cyan]",
            title_justify="left",
            show_lines=False,
            border_style="bright_black",
            header_style="bold bright_black",
            row_styles=["", "on #0a0a1a"],
            padding=(0, 1),
        )
        table.add_column("Status", justify="center", width=6, no_wrap=True)
        table.add_column("Tool", style="bold", no_wrap=True)
        table.add_column("Tests", justify="right", width=7)
        table.add_column("Pass", justify="right", width=7, style="green")
        table.add_column("Fail", justify="right", width=7)
        table.add_column("Rate", justify="right", width=7)
        table.add_column("Bar", min_width=22, no_wrap=True)

        for tr in report.tool_reports:
            pct = (tr.passed / tr.total_tests * 100) if tr.total_tests > 0 else 0
            bar = _bar(tr.passed, tr.failed, tr.errored, tr.total_tests, width=20)

            fail_str = (
                f"[red]{tr.failed}[/red]"
                if tr.failed > 0
                else f"[bright_black]{tr.failed}[/bright_black]"
            )

            table.add_row(
                _status_badge(tr),
                tr.tool_name,
                str(tr.total_tests),
                str(tr.passed),
                fail_str,
                f"[{_pct_color(pct)}]{pct:.0f}%[/{_pct_color(pct)}]",
                bar,
            )

        c.print(table)
        c.print()

    # ── Failure categories ───────────────────────────────────────────────

    def _render_failure_categories(self, report: TestReport) -> None:
        cats = report.summary.failure_categories
        if not cats:
            return

        c = self._console
        c.print("[bold bright_cyan]  Failure Categories[/bold bright_cyan]")

        total_failures = sum(cats.values())
        # Sort by count descending
        sorted_cats = sorted(cats.items(), key=lambda x: x[1], reverse=True)

        for cat_name, count in sorted_cats:
            pct = (count / total_failures * 100) if total_failures > 0 else 0
            bar_w = round(count / total_failures * 25) if total_failures > 0 else 0
            bar = "[red]█[/red]" * bar_w + "[bright_black]░[/bright_black]" * (25 - bar_w)

            # Clean up category name
            display_name = cat_name.replace("_", " ").title()
            c.print(
                f"  [bright_white]{display_name:<30}[/bright_white]"
                f" {bar} "
                f" [bold red]{count:>3}[/bold red]"
                f" [bright_black]({pct:.0f}%)[/bright_black]"
            )

        c.print()

    # ── Failures ─────────────────────────────────────────────────────────

    def _render_failures(self, report: TestReport) -> None:
        failures = report.all_failures
        if not failures:
            self._console.print(
                Panel(
                    "[bold green]  All tests passed![/bold green]",
                    border_style="green",
                    padding=(0, 2),
                )
            )
            self._console.print()
            return

        c = self._console
        c.print(
            f"[bold red]  Failures[/bold red] [bright_black]({len(failures)} total)[/bright_black]"
        )
        c.print()

        # Group failures by tool
        by_tool: dict[str, list[tuple[int, TestResult]]] = {}
        for i, result in enumerate(failures, 1):
            tool = result.test_case.tool_name
            if tool not in by_tool:
                by_tool[tool] = []
            by_tool[tool].append((i, result))

        for tool_name, tool_failures in by_tool.items():
            # Tool header
            c.print(
                f"  [bold bright_white]{tool_name}[/bold bright_white]"
                f" [bright_black]— {len(tool_failures)} failure{'s' if len(tool_failures) != 1 else ''}[/bright_black]"
            )

            for idx, result in tool_failures:
                self._render_single_failure(idx, result)

            c.print()

    def _render_single_failure(self, index: int, result: TestResult) -> None:
        case = result.test_case
        log = result.call_log
        category = result.failure_category.value if result.failure_category else "unknown"
        category_display = category.replace("_", " ").title()

        c = self._console

        # Compact failure entry
        mode_str = case.mode.value.upper()
        c.print(
            f"    [bright_black]{index:>3}.[/bright_black] "
            f"[red]✗[/red] "
            f"[bright_black][{mode_str}][/bright_black] "
            f"[white]{case.category}[/white]"
            f"  [bright_black]│[/bright_black] "
            f"[bright_black]{category_display}[/bright_black]"
            f"  [bright_black]│[/bright_black] "
            f"[bright_black]{log.duration_ms:.0f}ms[/bright_black]"
        )

        # Input (truncated)
        input_str = str(log.input_args)
        if len(input_str) > 120:
            input_str = input_str[:117] + "..."
        c.print(f"         [bright_black]Input:[/bright_black]  {input_str}")

        # Output (truncated)
        if log.transport_error:
            c.print(
                f"         [bright_black]Error:[/bright_black]  [red]{log.transport_error}[/red]"
            )
        elif log.response_text:
            output = log.response_text[:120]
            if len(log.response_text) > 120:
                output += "..."
            c.print(f"         [bright_black]Output:[/bright_black] {output}")

        # Failed checks
        failed_checks = [ck for ck in result.checks if not ck.passed]
        for ck in failed_checks:
            msg = ck.message[:100] if len(ck.message) > 100 else ck.message
            c.print(f"         [red]✗[/red] {ck.check_name} [bright_black]— {msg}[/bright_black]")

    # ── Footer ───────────────────────────────────────────────────────────

    def _render_footer(self, report: TestReport) -> None:
        c = self._console
        c.print(
            f"[bright_black]  ─── Generated by MCPSentinel v{report.mcpsentinel_version}"
            f" ───[/bright_black]"
        )
        c.print()
