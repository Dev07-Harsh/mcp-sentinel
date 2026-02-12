"""Test executor — executes a single test case against an MCP session.

Handles timeouts, connection errors, and unexpected exceptions,
recording everything into a ToolCallLog.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from mcpsentinel.models.enums import TestStatus
from mcpsentinel.models.test_result import TestResult, ToolCallLog

if TYPE_CHECKING:
    from mcp import ClientSession

    from mcpsentinel.logging.call_logger import CallLogger
    from mcpsentinel.models.test_case import TestCase

logger = logging.getLogger(__name__)


class TestExecutor:
    """Executes a single test case and returns a full result with call log.

    All MCP call errors are caught and recorded in the call log —
    the executor never raises for tool call failures.
    """

    def __init__(
        self,
        session: ClientSession,
        timeout: int,
        call_logger: CallLogger,
    ) -> None:
        self._session = session
        self._timeout = timeout
        self._call_logger = call_logger

    async def execute(self, test_case: TestCase) -> TestResult:
        """Execute a single test case and return the result.

        Args:
            test_case: The test case to execute.

        Returns:
            TestResult with populated call_log. Checks are NOT yet applied.
        """
        raw_req: dict[str, Any] = {
            "method": "tools/call",
            "params": {
                "name": test_case.tool_name,
                "arguments": test_case.input_args,
            },
        }

        call_log = ToolCallLog(
            timestamp=datetime.now(tz=timezone.utc).isoformat(),
            tool_name=test_case.tool_name,
            input_args=test_case.input_args,
            raw_request=raw_req,
        )

        start = time.monotonic()

        try:
            result = await asyncio.wait_for(
                self._session.call_tool(
                    name=test_case.tool_name,
                    arguments=test_case.input_args,
                ),
                timeout=self._timeout,
            )
            call_log.duration_ms = (time.monotonic() - start) * 1000
            call_log.response_received = True
            call_log.is_error_response = bool(getattr(result, "isError", False))
            call_log.response_content = _serialize_content(result)
            call_log.response_text = _extract_text(result)
            call_log.raw_response = _serialize_response(result)

            if call_log.is_error_response:
                call_log.error_message = call_log.response_text

        except asyncio.TimeoutError:
            call_log.duration_ms = (time.monotonic() - start) * 1000
            call_log.response_received = False
            call_log.transport_error = f"Timeout after {self._timeout}s"

        except (ConnectionError, BrokenPipeError, EOFError) as exc:
            call_log.duration_ms = (time.monotonic() - start) * 1000
            call_log.response_received = False
            call_log.transport_error = f"Connection error: {type(exc).__name__}: {exc}"

        except Exception as exc:
            call_log.duration_ms = (time.monotonic() - start) * 1000
            call_log.response_received = False
            call_log.transport_error = f"Unexpected error: {type(exc).__name__}: {exc}"
            logger.error(
                "Unexpected error executing test %s: %s",
                test_case.id,
                exc,
                exc_info=True,
            )

        self._call_logger.record(call_log)

        status = TestStatus.ERRORED if call_log.transport_error else TestStatus.PASSED

        return TestResult(
            test_case=test_case,
            call_log=call_log,
            status=status,
            checks=[],
            summary_message="",
        )


def _serialize_content(result: Any) -> list[dict[str, Any]]:
    """Serialize MCP response content to a list of dicts."""
    content = getattr(result, "content", []) or []
    serialized: list[dict[str, Any]] = []
    for item in content:
        entry: dict[str, Any] = {"type": getattr(item, "type", "unknown")}
        if hasattr(item, "text"):
            entry["text"] = item.text
        serialized.append(entry)
    return serialized


def _extract_text(result: Any) -> str | None:
    """Extract the first text content from an MCP response."""
    content = getattr(result, "content", []) or []
    for item in content:
        if hasattr(item, "text") and item.text:
            return str(item.text)
    return None


def _serialize_response(result: Any) -> dict[str, Any]:
    """Serialize the full MCP response to a dict for logging."""
    return {
        "isError": bool(getattr(result, "isError", False)),
        "content": _serialize_content(result),
        "meta": dict(getattr(result, "meta", {}) or {}),
    }
