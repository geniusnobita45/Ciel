"""
Ciel — Agent Router

Maps PlannedTask → TaskPayload for executor consumption.
Validates agent existence and skill support before routing.

The Router decides WHO should execute a task.
The Planner decides WHAT.
The Executor decides HOW.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from api.schemas.task import TaskPayload
from core.planner.schemas import PlannedTask
from utils.logger import get_logger

if TYPE_CHECKING:
    from agents.registry import AgentRegistry

logger = get_logger("core.router")


class RoutingError(Exception):
    """Raised when a task cannot be routed to a valid agent."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class AgentRouter:
    """
    Deterministic task-to-agent router.

    Responsibilities:
    1. Validate the target agent exists in the AgentRegistry
    2. Validate the agent supports the requested skill
    3. Construct a TaskPayload ready for the Executor
    """

    def __init__(self, agent_registry: AgentRegistry) -> None:
        self._agent_registry = agent_registry

    def resolve(
        self,
        planned_task: PlannedTask,
        request_id: str,
    ) -> TaskPayload:
        """
        Convert a PlannedTask into a TaskPayload for execution.

        Args:
            planned_task: Validated task from the Planner.
            request_id: Client-supplied request ID for correlation.

        Returns:
            TaskPayload ready for Executor.execute().

        Raises:
            RoutingError: If the agent does not exist or does not
                          support the requested skill.
        """
        # ── Validate agent exists ────────────────────────────
        from agents.registry import AgentNotFoundError

        try:
            agent = self._agent_registry.get(planned_task.agent)
        except AgentNotFoundError:
            msg = (
                f"Agent '{planned_task.agent}' not found in registry. "
                f"Available: {self._agent_registry.list_agents()}"
            )
            logger.error(
                "routing_agent_not_found",
                agent=planned_task.agent,
                skill=planned_task.skill,
            )
            raise RoutingError(msg)

        # ── Validate agent supports the skill ────────────────
        if planned_task.skill not in agent.supported_skills:
            msg = (
                f"Agent '{planned_task.agent}' does not support "
                f"skill '{planned_task.skill}'. "
                f"Supported: {agent.supported_skills}"
            )
            logger.error(
                "routing_skill_unsupported",
                agent=planned_task.agent,
                skill=planned_task.skill,
                supported=agent.supported_skills,
            )
            raise RoutingError(msg)

        # ── Build TaskPayload ────────────────────────────────
        task = TaskPayload(
            request_id=request_id,
            raw_command=planned_task.raw_command,
            intent=planned_task.task,
            agent=planned_task.agent,
            skill=planned_task.skill,
            params=planned_task.params,
            confidence=planned_task.confidence,
        )

        logger.info(
            "task_routed",
            task_id=task.task_id,
            request_id=request_id,
            agent=planned_task.agent,
            skill=planned_task.skill,
            priority=planned_task.priority,
        )

        return task
