"""Detailed per-call logging for MCP tool calls.

Records every tool call with full input/output/timing/error detail.
This is separate from Python's logging module — it captures structured
data for reports, not debug text.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from rich.console import Console

if TYPE_CHECKING:
    from mcpsentinel.models.test_result import ToolCallLog

logger = logging.getLogger(__name__)

MAX_DISPLAY_LENGTH = 80


class CallLogger:
    """Records every MCP tool call with full detail.

    Maintains a chronological list of ToolCallLog entries. Optionally
    prints each call in real-time (verbose mode).
    """

    def __init__(self, *, verbose: bool = False) -> None:
        self._logs: list[ToolCallLog] = []
        self._verbose = verbose
        self._console = Console(stderr=True)

    def record(self, log: ToolCallLog) -> None:
        """Record a call log and optionally print live.

        Args:
            log: The completed call log to record.
        """
        self._logs.append(log)
        logger.debug(
            "Call logged: tool=%s, duration=%.0fms, error=%s",
            log.tool_name,
            log.duration_ms,
            log.is_error_response or bool(log.transport_error),
        )
        if self._verbose:
            self._print_live(log)

    @property
    def logs(self) -> list[ToolCallLog]:
        """All recorded call logs in chronological order."""
        return list(self._logs)

    @property
    def failure_logs(self) -> list[ToolCallLog]:
        """Call logs that represent errors or transport failures."""
        return [log for log in self._logs if log.is_error_response or log.transport_error]

    def _print_live(self, log: ToolCallLog) -> None:
        """Print call details in real-time during execution."""
        if log.transport_error:
            symbol = "[red]✗[/red]"
            detail = f"[red]{log.transport_error}[/red]"
        elif log.is_error_response:
            symbol = "[yellow]![/yellow]"
            detail = _truncate(log.response_text or "error")
        else:
            symbol = "[green]✓[/green]"
            detail = _truncate(log.response_text or "ok")

        args_str = _truncate(str(log.input_args))
        self._console.print(
            f"  {symbol} {log.tool_name}({args_str}) → {log.duration_ms:.0f}ms | {detail}"
        )


def _truncate(text: str, max_length: int = MAX_DISPLAY_LENGTH) -> str:
    """Truncate a string with ellipsis if it exceeds max length."""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."
