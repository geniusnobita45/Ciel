"""
Ciel — Planner

The cognitive brain of CIEL. Produces deterministic execution plans
by decomposing commands, classifying sub-intents, and validating
every task against the live skill and agent registries.

Strict mode: if ANY sub-task fails validation, the ENTIRE plan is
rejected. No partial execution. No silent side effects.

Pipeline: Decompose → Classify Each → Validate → Score → Plan

The Planner decides WHAT should happen.
The Router decides WHO should do it.
The Executor decides HOW it runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from api.schemas.request import CommandRequest
from core.planner.schemas import ExecutionPlan, PlannedTask, RejectedTask
from core.planner.task_decomposer import TaskDecomposer
from utils.logger import get_logger

if TYPE_CHECKING:
    from agents.registry import AgentRegistry
    from core.classifier.command_classifier import CommandClassifier
    from skills.registry import SkillRegistry

logger = get_logger("core.planner")

# Skills that modify the filesystem or have irreversible effects
# must require confirmation before execution.
_CONFIRMATION_REQUIRED_SKILLS: frozenset[str] = frozenset({
    "delete_recursive",
    "format_disk",
})


class PlanningError(Exception):
    """Raised when the planner cannot produce a valid execution plan."""

    def __init__(self, plan: ExecutionPlan) -> None:
        self.plan = plan
        rejected_names = [r.raw_command for r in plan.rejected]
        super().__init__(
            f"Planning failed: {len(plan.rejected)} sub-task(s) rejected: "
            f"{rejected_names}"
        )


class Planner:
    """
    Deterministic execution planner.

    Responsibilities:
    1. Decompose compound commands into atomic sub-commands
    2. Classify each sub-command using the CommandClassifier
    3. Validate each classification against SkillRegistry + AgentRegistry
    4. Reject the ENTIRE plan if any sub-task is invalid (strict mode)
    5. Assign confidence, priority, and safety flags
    6. Return a complete ExecutionPlan
    """

    def __init__(
        self,
        classifier: CommandClassifier,
        decomposer: TaskDecomposer,
        skill_registry: SkillRegistry,
        agent_registry: AgentRegistry,
    ) -> None:
        self._classifier = classifier
        self._decomposer = decomposer
        self._skill_registry = skill_registry
        self._agent_registry = agent_registry

    def plan(self, request: CommandRequest) -> ExecutionPlan:
        """
        Produce a deterministic execution plan for the given command.

        Raises:
            PlanningError: If any sub-task cannot be validated.
                           Contains the full ExecutionPlan with rejection details.
        """
        logger.info(
            "planning_started",
            command=request.command,
            request_id=request.request_id,
        )

        # ── Step 1: Decompose ────────────────────────────────
        sub_commands = self._decomposer.decompose(request.command)

        if not sub_commands:
            plan = ExecutionPlan(
                request_id=request.request_id,
                raw_command=request.command,
                rejected=[
                    RejectedTask(
                        raw_command=request.command,
                        reason="Empty command after decomposition.",
                    )
                ],
                total_steps=0,
            )
            logger.warning(
                "planning_failed_empty",
                request_id=request.request_id,
            )
            raise PlanningError(plan)

        # ── Step 2: Classify + Validate each sub-command ─────
        planned_tasks: list[PlannedTask] = []
        rejected_tasks: list[RejectedTask] = []

        for priority, sub_cmd in enumerate(sub_commands, start=1):
            task_or_rejection = self._classify_and_validate(
                sub_cmd, request, priority
            )
            if isinstance(task_or_rejection, PlannedTask):
                planned_tasks.append(task_or_rejection)
            else:
                rejected_tasks.append(task_or_rejection)

        is_multi_step = len(sub_commands) > 1
        total_steps = len(sub_commands)

        plan = ExecutionPlan(
            request_id=request.request_id,
            raw_command=request.command,
            tasks=planned_tasks,
            rejected=rejected_tasks,
            is_multi_step=is_multi_step,
            total_steps=total_steps,
        )

        # ── Step 3: Strict validation ────────────────────────
        if not plan.is_valid:
            logger.warning(
                "planning_failed",
                request_id=request.request_id,
                valid_count=len(planned_tasks),
                rejected_count=len(rejected_tasks),
                rejected=[r.raw_command for r in rejected_tasks],
            )
            raise PlanningError(plan)

        logger.info(
            "planning_completed",
            request_id=request.request_id,
            task_count=len(planned_tasks),
            is_multi_step=is_multi_step,
            tasks=[t.task for t in planned_tasks],
        )

        return plan

    def _classify_and_validate(
        self,
        sub_command: str,
        request: CommandRequest,
        priority: int,
    ) -> PlannedTask | RejectedTask:
        """
        Classify a single sub-command and validate against registries.

        Returns PlannedTask on success, RejectedTask on failure.
        """
        from api.schemas.request import CommandRequest as CR
        from core.classifier.command_classifier import UnknownCommandError

        # Build a synthetic CommandRequest for the sub-command
        sub_request = CR(
            command=sub_command,
            source=request.source,
            request_id=request.request_id,
        )

        # ── Classify ─────────────────────────────────────────
        try:
            task_payload = self._classifier.classify(sub_request)
        except UnknownCommandError:
            return RejectedTask(
                raw_command=sub_command,
                reason=f"No classification rule matches: '{sub_command}'.",
            )

        # ── Validate skill exists in registry ────────────────
        if task_payload.skill not in self._skill_registry.list_skills():
            return RejectedTask(
                raw_command=sub_command,
                reason=(
                    f"Skill '{task_payload.skill}' is not registered. "
                    f"Available: {self._skill_registry.list_skills()}"
                ),
            )

        # ── Validate agent exists in registry ────────────────
        if task_payload.agent not in self._agent_registry.list_agents():
            return RejectedTask(
                raw_command=sub_command,
                reason=(
                    f"Agent '{task_payload.agent}' is not registered. "
                    f"Available: {self._agent_registry.list_agents()}"
                ),
            )

        # ── Validate agent supports the skill (Phase 3.1) ────
        from agents.registry import AgentNotFoundError

        try:
            agent = self._agent_registry.get(task_payload.agent)
        except AgentNotFoundError:
            # Should not happen since we just checked list_agents,
            # but handle defensively for production safety.
            return RejectedTask(
                raw_command=sub_command,
                reason=(
                    f"Agent '{task_payload.agent}' disappeared during "
                    f"validation (registry inconsistency)."
                ),
            )

        if task_payload.skill not in agent.supported_skills:
            return RejectedTask(
                raw_command=sub_command,
                reason=(
                    f"Agent '{task_payload.agent}' does not support "
                    f"skill '{task_payload.skill}'. "
                    f"Supported: {agent.supported_skills}"
                ),
            )

        # ── Build PlannedTask ────────────────────────────────
        return PlannedTask(
            task=task_payload.intent,
            agent=task_payload.agent,
            skill=task_payload.skill,
            confidence=task_payload.confidence,
            priority=priority,
            requires_confirmation=(
                task_payload.skill in _CONFIRMATION_REQUIRED_SKILLS
            ),
            metadata={},
            params=task_payload.params,
            raw_command=sub_command,
        )
