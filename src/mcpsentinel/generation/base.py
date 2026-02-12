"""Base class for test case generators.

All generators (schema, fuzz, AI in future) implement this interface.
Adding a new generation mode = creating a new file with a BaseGenerator subclass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcpsentinel.discovery.models import ToolInfo
    from mcpsentinel.models.test_case import TestCase


class BaseGenerator(ABC):
    """Abstract base for test case generators.

    Each generator takes a ToolInfo and produces a list of TestCase objects.
    Generators are stateless — all tool-specific logic derives from the ToolInfo.
    """

    @abstractmethod
    def generate(self, tool: ToolInfo) -> list[TestCase]:
        """Generate test cases for the given tool.

        Args:
            tool: Analyzed tool metadata including parsed parameter info.

        Returns:
            Ordered list of test cases.
        """
        ...
