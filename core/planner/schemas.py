"""
Ciel — Planning Layer Schemas

Defines the data structures produced by the Planner and consumed
by the Router and API layer.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PlannedTask(BaseModel):
    """
    A single validated, executable task in the execution plan.

    This is the contract between the Planner and the Router/Executor.
    Matches the required plan output format exactly.
    """

    task: str = Field(
        ...,
        description="Classified intent name (e.g., 'organize_files').",
    )
    agent: str = Field(
        ...,
        description="Target agent key (e.g., 'os').",
    )
    skill: str = Field(
        ...,
        description="Target skill key (e.g., 'file_organizer').",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Classification confidence (rule-based = 1.0).",
    )
    priority: int = Field(
        ...,
        ge=1,
        description="Execution order. 1 = first.",
    )
    requires_confirmation: bool = Field(
        default=False,
        description="Whether the task requires human confirmation before execution.",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary planning metadata.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Skill-specific execution parameters.",
    )
    raw_command: str = Field(
        default="",
        description="The sub-command string that produced this task.",
    )
    depends_on: list[str] = Field(
        default_factory=list,
        description=(
            "Task names this task depends on (for execution ordering). "
            "WARNING: resolved by name, not ID. Avoid duplicate task names "
            "in plans that use dependencies."
        ),
    )


class RejectedTask(BaseModel):
    """A sub-command that the planner could not resolve to a valid task."""

    raw_command: str = Field(
        ...,
        description="The sub-command that failed classification or validation.",
    )
    reason: str = Field(
        ...,
        description="Why this sub-command was rejected.",
    )


class ExecutionPlan(BaseModel):
    """
    Complete execution plan produced by the Planner.

    In strict mode, if `rejected` is non-empty, the plan is INVALID
    and the executor MUST NOT run any tasks.
    """

    request_id: str = Field(
        ...,
        description="Client-supplied request ID.",
    )
    raw_command: str = Field(
        ...,
        description="Original full command string.",
    )
    tasks: list[PlannedTask] = Field(
        default_factory=list,
        description="Validated, executable tasks in priority order.",
    )
    rejected: list[RejectedTask] = Field(
        default_factory=list,
        description="Sub-commands that failed validation.",
    )
    is_multi_step: bool = Field(
        default=False,
        description="True if the original command decomposed into multiple steps.",
    )
    total_steps: int = Field(
        default=0,
        ge=0,
        description="Total number of sub-commands (valid + rejected).",
    )

    @property
    def is_valid(self) -> bool:
        """Plan is valid only if there are tasks AND no rejections."""
        return len(self.tasks) > 0 and len(self.rejected) == 0
