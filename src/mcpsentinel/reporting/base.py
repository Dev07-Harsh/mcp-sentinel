"""Base class for report renderers.

All reporters (terminal, JSON, HTML, JUnit) implement this interface.
Adding a new format = creating a new file with a BaseReporter subclass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from mcpsentinel.models.report import TestReport


class BaseReporter(ABC):
    """Abstract base for report renderers.

    Each reporter takes a TestReport and renders it to a specific format.
    """

    @abstractmethod
    def render(self, report: TestReport, output_dir: Path) -> Path | None:
        """Render the report.

        Args:
            report: The complete test report to render.
            output_dir: Directory for file output (ignored by terminal reporter).

        Returns:
            Path to the generated file, or None for terminal-only output.
        """
        ...
