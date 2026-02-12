"""JUnit XML reporter — CI-compatible test output.

Produces JUnit XML compatible with GitHub Actions, Jenkins, GitLab CI, etc.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from xml.etree.ElementTree import Element, SubElement, tostring

from mcpsentinel.models.enums import TestStatus
from mcpsentinel.reporting.base import BaseReporter

if TYPE_CHECKING:
    from pathlib import Path

    from mcpsentinel.models.report import TestReport

logger = logging.getLogger(__name__)


class JunitReporter(BaseReporter):
    """Renders the test report as JUnit XML."""

    def render(self, report: TestReport, output_dir: Path) -> Path | None:
        """Write the report as JUnit XML.

        Args:
            report: The complete test report.
            output_dir: Directory for the output file.

        Returns:
            Path to the generated XML file.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        stamp = report.timestamp[:19].replace(":", "-").replace("T", "_")
        output_path = output_dir / f"mcpsentinel-report-{stamp}.xml"

        root = Element("testsuites")
        root.set("name", "MCPSentinel")
        root.set("tests", str(report.summary.total_test_cases))
        root.set("failures", str(report.summary.total_failed))
        root.set("errors", str(report.summary.total_errored))
        root.set("time", str(report.summary.duration_seconds))

        for tool_report in report.tool_reports:
            suite = SubElement(root, "testsuite")
            suite.set("name", tool_report.tool_name)
            suite.set("tests", str(tool_report.total_tests))
            suite.set("failures", str(tool_report.failed))
            suite.set("errors", str(tool_report.errored))

            for result in tool_report.results:
                testcase = SubElement(suite, "testcase")
                testcase.set("name", result.test_case.id)
                testcase.set("classname", f"mcpsentinel.{result.test_case.mode.value}")
                testcase.set("time", f"{result.call_log.duration_ms / 1000:.3f}")

                if result.status == TestStatus.FAILED:
                    failure = SubElement(testcase, "failure")
                    category = (
                        result.failure_category.value if result.failure_category else "unknown"
                    )
                    failure.set("message", category)
                    failure.text = result.summary_message

                elif result.status == TestStatus.ERRORED:
                    error = SubElement(testcase, "error")
                    error.set("message", result.call_log.transport_error or "unknown error")
                    error.text = result.summary_message

        xml_bytes = tostring(root, encoding="unicode", xml_declaration=True)

        try:
            output_path.write_text(xml_bytes, encoding="utf-8")
            logger.info("JUnit XML report written to %s", output_path)
        except OSError as exc:
            logger.error("Failed to write JUnit report: %s", exc)
            return None

        return output_path
