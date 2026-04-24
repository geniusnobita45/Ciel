"""
Ciel — Base Agent Interface

All agents MUST inherit from BaseAgent and implement:
- name (property)
- supported_skills (property)

The default handle() implementation resolves the skill and delegates.
Override only if custom pre/post-processing is needed.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod

from api.schemas.task import AgentResult, SkillResult, TaskPayload
from config.constants import ErrorCode, TaskStatus
from skills.registry import SkillNotFoundError, SkillRegistry
from utils.logger import get_logger


class BaseAgent(ABC):
    """
    Thin wrapper that delegates work to skills.

    Contract:
    - Agents do NOT contain intelligence or business logic.
    - Agents resolve the correct skill, call it, and wrap the result.
    - Agents NEVER call other agents.
    """

    def __init__(self, skill_registry: SkillRegistry) -> None:
        self._skill_registry = skill_registry
        self._logger = get_logger(f"agent.{self.name}")

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique agent identifier (e.g., 'os')."""
        ...

    @property
    @abstractmethod
    def supported_skills(self) -> list[str]:
        """List of skill names this agent can invoke."""
        ...

    async def handle(self, task: TaskPayload) -> AgentResult:
        """
        Receive task → resolve skill → execute → wrap result.

        This is the default implementation. Override only if the agent
        needs custom pre/post processing around the skill call.
        """
        start = time.perf_counter_ns()

        # Validate that the requested skill is supported by this agent
        if task.skill not in self.supported_skills:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            msg = (
                f"Agent '{self.name}' does not support skill '{task.skill}'. "
                f"Supported: {self.supported_skills}"
            )
            self._logger.warning("unsupported_skill", skill=task.skill)
            return AgentResult(
                agent=self.name,
                skill=task.skill,
                task_id=task.task_id,
                status=TaskStatus.ERROR,
                message=msg,
                error=msg,
                error_code=ErrorCode.SKILL_NOT_FOUND,
                duration_ms=duration_ms,
            )

        # Resolve the skill from the registry
        try:
            skill = self._skill_registry.get(task.skill)
        except SkillNotFoundError as e:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            msg = str(e)
            self._logger.error(
                "skill_not_found_in_registry",
                task_id=task.task_id,
                skill=task.skill,
            )
            return AgentResult(
                agent=self.name,
                skill=task.skill,
                task_id=task.task_id,
                status=TaskStatus.ERROR,
                message=msg,
                error=msg,
                error_code=ErrorCode.SKILL_NOT_FOUND,
                duration_ms=duration_ms,
            )

        # Execute the skill
        self._logger.info(
            "agent_handling_task",
            task_id=task.task_id,
            request_id=task.request_id,
            skill=task.skill,
        )

        skill_result: SkillResult = await skill.run(task.params)

        duration_ms = (time.perf_counter_ns() - start) // 1_000_000

        self._logger.info(
            "agent_task_complete",
            task_id=task.task_id,
            status=skill_result.status,
            duration_ms=duration_ms,
        )

        return AgentResult(
            agent=self.name,
            skill=task.skill,
            task_id=task.task_id,
            status=skill_result.status,
            message=skill_result.message,
            data=skill_result.data,
            error=skill_result.error,
            error_code=(
                ErrorCode.SKILL_EXECUTION_ERROR
                if skill_result.status == TaskStatus.ERROR
                else None
            ),
            duration_ms=duration_ms,
        )
