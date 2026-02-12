"""Test runner — the main orchestration pipeline.

Connects → discovers → generates → executes → checks → reports.
This is the central entry point called by the CLI.

Features:
- Crash recovery: if the server dies mid-run, reconnects and continues.
- Concurrent execution: runs multiple tests in parallel with configurable concurrency.
- Rate limiting: optional delay between test executions.
"""

from __future__ import annotations

import asyncio
import fnmatch
import logging
import time
from datetime import datetime
from typing import TYPE_CHECKING, Any

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from mcpsentinel.client.session import open_mcp_session
from mcpsentinel.discovery.analyzer import ToolAnalyzer
from mcpsentinel.errors import NoToolsFoundError
from mcpsentinel.evaluation.fuzz_checker import FuzzChecker
from mcpsentinel.evaluation.schema_checker import SchemaChecker
from mcpsentinel.execution.executor import TestExecutor
from mcpsentinel.generation.fuzz_gen import FuzzTestGenerator
from mcpsentinel.generation.schema_gen import SchemaTestGenerator
from mcpsentinel.logging.call_logger import CallLogger
from mcpsentinel.models.enums import FailureCategory, Severity, TestMode, TestStatus
from mcpsentinel.models.report import ModeSummary, Summary, TestReport, ToolReport
from mcpsentinel.models.test_result import CheckResult, TestResult, ToolCallLog

if TYPE_CHECKING:
    from mcpsentinel.config.models import MCPSentinelConfig
    from mcpsentinel.discovery.models import ToolInfo
    from mcpsentinel.evaluation.base import BaseChecker
    from mcpsentinel.generation.base import BaseGenerator
    from mcpsentinel.models.test_case import TestCase

logger = logging.getLogger(__name__)

_MAX_RECONNECT_ATTEMPTS = 3
_RECONNECT_DELAY_SECONDS = 2


class TestRunner:
    """The main pipeline: connect → discover → generate → execute → check → report.

    Orchestrates the entire test run lifecycle. Reports are built from
    the accumulated results regardless of whether all tests complete.

    Features crash recovery: if the server dies mid-run, the runner will
    attempt to reconnect up to 3 times before giving up. Partial results
    are always preserved — you never lose completed test results.
    """

    async def run(
        self,
        config: MCPSentinelConfig,
        retry_ids: set[str] | None = None,
    ) -> TestReport:
        """Execute a full test run with crash recovery.

        Args:
            config: Fully resolved MCPSentinel configuration.
            retry_ids: If provided, only run test cases whose IDs are in this set.

        Returns:
            Complete TestReport with all results and call logs.

        Raises:
            NoToolsFoundError: If no tools match the configured filters.
        """
        call_logger = CallLogger(verbose=config.reporting.verbose)
        start_time = time.monotonic()
        server_info: dict[str, Any] = {}
        all_results: list[TestResult] = []
        total_tools_on_server = 0
        tools: list[ToolInfo] = []
        remaining_cases: list[TestCase] = []
        console = Console(stderr=True)

        async with open_mcp_session(config.server) as ctx:
            server_info = ctx.server_info

            # ── DISCOVER ──
            analyzer = ToolAnalyzer()
            all_tools = await analyzer.analyze(ctx.session)
            total_tools_on_server = len(all_tools)
            tools = _apply_filters(all_tools, config)

            if not tools:
                raise NoToolsFoundError(
                    f"No tools found matching filters. "
                    f"Server has {total_tools_on_server} tool(s) total."
                )

            generators = _build_generators(config)
            all_cases: list[TestCase] = []
            for tool in tools:
                for gen in generators:
                    all_cases.extend(gen.generate(tool))

            if retry_ids:
                all_cases = [c for c in all_cases if c.id in retry_ids]
                logger.info(
                    "Retry filter: %d test case(s) selected",
                    len(all_cases),
                )

            logger.info(
                "Generated %d test case(s) for %d tool(s)",
                len(all_cases),
                len(tools),
            )

            # ── EXECUTE + CHECK with crash recovery ──
            checkers = _build_checkers()
            executor = TestExecutor(ctx.session, config.execution.timeout_per_tool, call_logger)
            remaining_cases = list(all_cases)

            concurrency = config.execution.concurrency
            rate_limit_ms = config.execution.rate_limit_ms

            progress = Progress(
                SpinnerColumn(),
                TextColumn("[bold]{task.description}[/bold]"),
                BarColumn(bar_width=40, complete_style="green", finished_style="green"),
                MofNCompleteColumn(),
                TextColumn("[dim]{task.fields[counters]}[/dim]"),
                TimeElapsedColumn(),
                console=Console(stderr=True),
                disable=config.reporting.quiet,
            )
            passed = 0
            failed = 0
            errored = 0

            with progress:
                task_id = progress.add_task(
                    "Testing...",
                    total=len(all_cases),
                    counters="",
                )

                if concurrency > 1:
                    # ── Concurrent execution ──
                    semaphore = asyncio.Semaphore(concurrency)

                    async def _run_one(case: TestCase) -> TestResult:
                        async with semaphore:
                            if rate_limit_ms > 0:
                                await asyncio.sleep(rate_limit_ms / 1000)
                            result = await executor.execute(case)
                            checker = checkers.get(case.mode)
                            if checker:
                                result = checker.check(result)
                            return result

                    batch_size = min(concurrency * 2, len(remaining_cases))
                    while remaining_cases:
                        batch = remaining_cases[:batch_size]
                        remaining_cases = remaining_cases[batch_size:]

                        try:
                            tasks = [_run_one(case) for case in batch]
                            raw_results = await asyncio.gather(*tasks, return_exceptions=True)

                            for i, raw in enumerate(raw_results):
                                if isinstance(raw, BaseException):
                                    result = _make_crash_result(batch[i], str(raw))
                                else:
                                    result = raw
                                all_results.append(result)
                                if result.status == TestStatus.PASSED:
                                    passed += 1
                                elif result.status == TestStatus.FAILED:
                                    failed += 1
                                else:
                                    errored += 1
                                progress.update(
                                    task_id,
                                    advance=1,
                                    description=batch[i].tool_name,
                                    counters=f"{passed} passed  {failed} failed",
                                )
                        except (ConnectionError, BrokenPipeError, EOFError) as exc:
                            logger.warning("Server crashed during batch: %s", exc)
                            remaining_cases = batch + remaining_cases
                            break
                else:
                    # ── Sequential execution with crash recovery ──
                    crash_count = 0
                    while remaining_cases:
                        case = remaining_cases[0]
                        progress.update(task_id, description=case.tool_name)

                        try:
                            if rate_limit_ms > 0:
                                await asyncio.sleep(rate_limit_ms / 1000)
                            result = await executor.execute(case)
                            checker = checkers.get(case.mode)
                            if checker:
                                result = checker.check(result)
                            all_results.append(result)
                            remaining_cases.pop(0)
                            crash_count = 0

                            if result.status == TestStatus.PASSED:
                                passed += 1
                            elif result.status == TestStatus.FAILED:
                                failed += 1
                            else:
                                errored += 1
                            progress.update(
                                task_id,
                                advance=1,
                                counters=f"{passed} passed  {failed} failed",
                            )
                        except (ConnectionError, BrokenPipeError, EOFError) as exc:
                            crash_count += 1
                            logger.warning(
                                "Server crash detected (attempt %d/%d): %s",
                                crash_count,
                                _MAX_RECONNECT_ATTEMPTS,
                                exc,
                            )
                            if crash_count >= _MAX_RECONNECT_ATTEMPTS:
                                result = _make_crash_result(case, str(exc))
                                all_results.append(result)
                                remaining_cases.pop(0)
                                errored += 1
                                progress.update(task_id, advance=1)
                                break
                            break

        # ── Reconnect loop for crash recovery ──
        reconnect_attempts = 0
        while remaining_cases and reconnect_attempts < _MAX_RECONNECT_ATTEMPTS:
            reconnect_attempts += 1
            if not config.reporting.quiet:
                console.print(
                    f"\n[yellow]Server connection lost. "
                    f"Reconnecting (attempt {reconnect_attempts}/{_MAX_RECONNECT_ATTEMPTS})...[/yellow]"
                )
            await asyncio.sleep(_RECONNECT_DELAY_SECONDS)

            try:
                async with open_mcp_session(config.server) as ctx:
                    executor = TestExecutor(
                        ctx.session,
                        config.execution.timeout_per_tool,
                        call_logger,
                    )
                    checkers = _build_checkers()
                    if not config.reporting.quiet:
                        console.print("[green]Reconnected. Continuing tests...[/green]")

                    while remaining_cases:
                        case = remaining_cases[0]
                        try:
                            if config.execution.rate_limit_ms > 0:
                                await asyncio.sleep(config.execution.rate_limit_ms / 1000)
                            result = await executor.execute(case)
                            checker = checkers.get(case.mode)
                            if checker:
                                result = checker.check(result)
                            all_results.append(result)
                            remaining_cases.pop(0)
                            if result.status == TestStatus.PASSED:
                                passed += 1
                            elif result.status == TestStatus.FAILED:
                                failed += 1
                            else:
                                errored += 1
                        except (ConnectionError, BrokenPipeError, EOFError):
                            break
            except (OSError, ConnectionError, BrokenPipeError, EOFError) as exc:
                logger.warning("Reconnection attempt %d failed: %s", reconnect_attempts, exc)

        # Mark any remaining cases as errored (server unrecoverable)
        for case in remaining_cases:
            result = _make_crash_result(case, "Server crashed and could not reconnect")
            all_results.append(result)
            errored += 1

        if remaining_cases and not config.reporting.quiet:
            console.print(
                f"[red]Could not reconnect after {_MAX_RECONNECT_ATTEMPTS} attempts. "
                f"{len(remaining_cases)} test(s) marked as errored.[/red]"
            )

        duration = time.monotonic() - start_time
        report = _build_report(
            results=all_results,
            tools=tools,
            config=config,
            server_info=server_info,
            call_logs=call_logger.logs,
            duration=duration,
            total_tools_on_server=total_tools_on_server,
        )

        logger.info(
            "Test run complete: %d passed, %d failed, %d errored (%.1fs)",
            report.summary.total_passed,
            report.summary.total_failed,
            report.summary.total_errored,
            duration,
        )

        return report


def _make_crash_result(case: TestCase, error_msg: str) -> TestResult:
    """Create a TestResult for a test that couldn't execute due to server crash."""
    call_log = ToolCallLog(
        timestamp=datetime.now().astimezone().isoformat(),
        tool_name=case.tool_name,
        input_args=case.input_args,
        response_received=False,
        transport_error=f"Server crash: {error_msg}",
        duration_ms=0.0,
    )
    return TestResult(
        test_case=case,
        status=TestStatus.ERRORED,
        call_log=call_log,
        checks=[
            CheckResult(
                check_name="server_alive",
                passed=False,
                message=f"Server crashed before test could execute: {error_msg}",
                severity=Severity.CRITICAL,
            )
        ],
        failure_category=FailureCategory.CRASH,
        summary_message=f"Server crash: {error_msg}",
    )


def _apply_filters(tools: list[ToolInfo], config: MCPSentinelConfig) -> list[ToolInfo]:
    """Apply include/exclude glob patterns to the tool list."""
    filtered = tools

    if config.execution.tools_pattern:
        filtered = [t for t in filtered if fnmatch.fnmatch(t.name, config.execution.tools_pattern)]
        logger.info(
            "Include filter '%s': %d/%d tools",
            config.execution.tools_pattern,
            len(filtered),
            len(tools),
        )

    if config.execution.exclude_pattern:
        filtered = [
            t for t in filtered if not fnmatch.fnmatch(t.name, config.execution.exclude_pattern)
        ]
        logger.info(
            "Exclude filter '%s': %d tools remaining",
            config.execution.exclude_pattern,
            len(filtered),
        )

    return filtered


def _build_generators(config: MCPSentinelConfig) -> list[BaseGenerator]:
    """Create generators for the active modes."""
    generators: list[BaseGenerator] = []
    if config.schema_mode.enabled:
        generators.append(SchemaTestGenerator())
    if config.fuzz_mode.enabled:
        generators.append(FuzzTestGenerator(seed=config.fuzz_mode.seed))
    return generators


def _build_checkers() -> dict[TestMode, BaseChecker]:
    """Create checkers for each mode."""
    return {
        TestMode.SCHEMA: SchemaChecker(),
        TestMode.FUZZ: FuzzChecker(),
    }


def _build_report(
    results: list[TestResult],
    tools: list[ToolInfo],
    config: MCPSentinelConfig,
    server_info: dict[str, Any],
    call_logs: list[ToolCallLog],
    duration: float,
    total_tools_on_server: int,
) -> TestReport:
    """Build the complete TestReport from accumulated results."""
    from mcpsentinel import __version__

    tool_reports: list[ToolReport] = []
    for tool in tools:
        tool_results = [r for r in results if r.test_case.tool_name == tool.name]
        passed = sum(1 for r in tool_results if r.status == TestStatus.PASSED)
        failed = sum(1 for r in tool_results if r.status == TestStatus.FAILED)
        errored = sum(1 for r in tool_results if r.status == TestStatus.ERRORED)

        failure_cats: dict[str, int] = {}
        for r in tool_results:
            if r.failure_category:
                cat = r.failure_category.value
                failure_cats[cat] = failure_cats.get(cat, 0) + 1

        tool_reports.append(
            ToolReport(
                tool_name=tool.name,
                tool_description=tool.description,
                input_schema=tool.input_schema,
                total_tests=len(tool_results),
                passed=passed,
                failed=failed,
                errored=errored,
                results=tool_results,
                failure_categories=failure_cats,
            )
        )

    total_passed = sum(1 for r in results if r.status == TestStatus.PASSED)
    total_failed = sum(1 for r in results if r.status == TestStatus.FAILED)
    total_errored = sum(1 for r in results if r.status == TestStatus.ERRORED)
    total = len(results)

    all_failure_cats: dict[str, int] = {}
    for r in results:
        if r.failure_category:
            cat = r.failure_category.value
            all_failure_cats[cat] = all_failure_cats.get(cat, 0) + 1

    mode_summaries: list[ModeSummary] = []
    for mode in config.modes:
        mode_results = [r for r in results if r.test_case.mode == mode]
        mode_summaries.append(
            ModeSummary(
                mode=mode,
                total=len(mode_results),
                passed=sum(1 for r in mode_results if r.status == TestStatus.PASSED),
                failed=sum(1 for r in mode_results if r.status == TestStatus.FAILED),
                errored=sum(1 for r in mode_results if r.status == TestStatus.ERRORED),
            )
        )

    pass_rate = (total_passed / total * 100) if total > 0 else 0.0

    summary = Summary(
        total_tools_tested=len(tools),
        total_tools_on_server=total_tools_on_server,
        total_test_cases=total,
        total_passed=total_passed,
        total_failed=total_failed,
        total_errored=total_errored,
        pass_rate=round(pass_rate, 1),
        modes_run=config.modes,
        mode_summaries=mode_summaries,
        duration_seconds=round(duration, 2),
        failure_categories=all_failure_cats,
    )

    all_failures = [r for r in results if r.status in (TestStatus.FAILED, TestStatus.ERRORED)]

    return TestReport(
        mcpsentinel_version=__version__,
        timestamp=datetime.now().astimezone().isoformat(),
        server_info=server_info,
        transport=config.server.transport.value,
        config_used=config.model_dump(mode="json"),
        summary=summary,
        tool_reports=tool_reports,
        all_failures=all_failures,
        call_logs=call_logs,
    )
