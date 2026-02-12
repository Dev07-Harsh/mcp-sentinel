"""Base class for test result checkers.

All checkers (schema, fuzz, AI in future) implement this interface.
Adding a new checker = creating a new file with a BaseChecker subclass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcpsentinel.models.test_result import TestResult


class BaseChecker(ABC):
    """Abstract base for test result checkers.

    Each checker receives a TestResult (with populated call_log) and
    applies its checks, updating the result's checks list, status,
    failure_category, and summary_message.
    """

    @abstractmethod
    def check(self, result: TestResult) -> TestResult:
        """Apply checks to a test result and update its status.

        Args:
            result: TestResult with call_log populated, checks empty.

        Returns:
            The same TestResult with checks, status, and category set.
        """
        ...
