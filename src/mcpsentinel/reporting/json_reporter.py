"""JSON reporter — machine-readable full report output.

Serializes the entire TestReport model to a JSON file.
Contains everything: summary, per-tool results, all call logs.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from mcpsentinel.reporting.base import BaseReporter

if TYPE_CHECKING:
    from pathlib import Path

    from mcpsentinel.models.report import TestReport

logger = logging.getLogger(__name__)


class JsonReporter(BaseReporter):
    """Renders the full test report as a JSON file."""

    def render(self, report: TestReport, output_dir: Path) -> Path | None:
        """Write the report as JSON.

        Args:
            report: The complete test report.
            output_dir: Directory for the output file.

        Returns:
            Path to the generated JSON file.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        stamp = report.timestamp[:19].replace(":", "-").replace("T", "_")
        output_path = output_dir / f"mcpsentinel-report-{stamp}.json"

        data = report.model_dump(mode="json")

        try:
            with output_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            logger.info("JSON report written to %s", output_path)
        except OSError as exc:
            logger.error("Failed to write JSON report: %s", exc)
            return None

        return output_path
