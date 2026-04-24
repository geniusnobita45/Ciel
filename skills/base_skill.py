"""
Ciel — Base Skill Interface

All skills MUST inherit from BaseSkill and implement:
- name (property)
- _execute(params) → dict  (result data including 'message')
- validate_params(params) → None or raise ValueError
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from api.schemas.task import SkillResult
from config.constants import TaskStatus
from utils.logger import get_logger


class BaseSkill(ABC):
    """
    Atomic, single-purpose action.

    Contract:
    - Skills do ONE thing.
    - Skills NEVER orchestrate or call other skills.
    - Skills NEVER raise exceptions to the caller — all errors are
      caught internally and returned in SkillResult.
    - Skills MUST return a 'message' key in their result data.
    """

    def __init__(self) -> None:
        self._logger = get_logger(f"skill.{self.name}")

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique skill identifier (e.g., 'file_organizer')."""
        ...

    @abstractmethod
    async def _execute(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Internal execution logic. Implement this in subclasses.

        Must return a dict containing at minimum a 'message' key
        with a human-readable summary of what happened.

        Args:
            params: Validated, skill-specific parameters.

        Returns:
            dict of result data (must include 'message').

        Raises:
            Any exception — will be caught by run().
        """
        ...

    @abstractmethod
    def validate_params(self, params: dict[str, Any]) -> None:
        """
        Validate params before execution.

        Raises:
            ValueError: If params are invalid.
        """
        ...

    async def run(self, params: dict[str, Any]) -> SkillResult:
        """
        Public entry point. Validates, executes, and wraps result.

        This method NEVER raises. All errors are captured in SkillResult.
        """
        start = time.perf_counter_ns()

        try:
            self.validate_params(params)
        except ValueError as e:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            self._logger.warning("param_validation_failed", error=str(e))
            return SkillResult(
                skill=self.name,
                status=TaskStatus.ERROR,
                message=f"Parameter validation failed: {e}",
                error=f"Parameter validation failed: {e}",
                duration_ms=duration_ms,
            )

        try:
            self._logger.info("skill_executing", params=params)
            data = await self._execute(params)
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000

            # Extract message from data, or use a generic one
            message = data.pop("message", f"Skill '{self.name}' completed.")

            self._logger.info(
                "skill_completed",
                duration_ms=duration_ms,
                data_keys=list(data.keys()),
            )
            return SkillResult(
                skill=self.name,
                status=TaskStatus.SUCCESS,
                message=message,
                data=data,
                duration_ms=duration_ms,
            )

        except Exception as e:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            self._logger.error(
                "skill_execution_error",
                error=str(e),
                error_type=type(e).__name__,
                duration_ms=duration_ms,
            )
            return SkillResult(
                skill=self.name,
                status=TaskStatus.ERROR,
                message=f"Execution failed: {type(e).__name__}",
                error=f"{type(e).__name__}: {e}",
                duration_ms=duration_ms,
            )
