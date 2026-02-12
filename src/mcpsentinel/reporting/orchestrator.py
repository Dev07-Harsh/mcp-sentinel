"""Report orchestrator — dispatches to the appropriate reporters.

Called by the CLI after the test run completes.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from rich.console import Console

from mcpsentinel.reporting.html_reporter import HtmlReporter
from mcpsentinel.reporting.json_reporter import JsonReporter
from mcpsentinel.reporting.junit_reporter import JunitReporter
from mcpsentinel.reporting.terminal import TerminalReporter

if TYPE_CHECKING:
    from pathlib import Path

    from mcpsentinel.config.models import MCPSentinelConfig
    from mcpsentinel.models.report import TestReport
    from mcpsentinel.reporting.base import BaseReporter

logger = logging.getLogger(__name__)

console = Console(stderr=True)


def render_reports(report: TestReport, config: MCPSentinelConfig) -> None:
    """Render the report in all configured formats.

    Args:
        report: The complete test report.
        config: MCPSentinel configuration with reporting settings.
    """
    output_dir = config.reporting.output_dir
    formats = config.reporting.formats
    generated_files: list[str] = []

    for fmt in formats:
        try:
            reporter = _get_reporter(fmt, config)
            result_path = reporter.render(report, output_dir)
            if result_path:
                generated_files.append(str(result_path))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            logger.error("Failed to render %s report: %s", fmt, exc)
            console.print(f"[yellow]Warning: Failed to generate {fmt} report: {exc}[/yellow]")

    if generated_files:
        console.print("\n[dim]Reports written to:[/dim]")
        for path in generated_files:
            console.print(f"  [dim]{path}[/dim]")


def _get_reporter(fmt: str, config: MCPSentinelConfig) -> BaseReporter | _NullReporter:
    """Get the appropriate reporter for the format string."""
    match fmt.lower():
        case "terminal":
            return TerminalReporter(
                quiet=config.reporting.quiet,
                verbose=config.reporting.verbose,
            )
        case "json":
            return JsonReporter()
        case "html":
            return HtmlReporter()
        case "junit":
            return JunitReporter()
        case _:
            logger.warning("Unknown report format '%s', skipping", fmt)
            return _NullReporter()


class _NullReporter:
    """Placeholder for unknown formats — does nothing."""

    def render(self, report: TestReport, output_dir: Path) -> None:
        return None
