"""
Ciel — Task State Model

The source of truth for every task's execution lifecycle.
Deterministic, auditable, and complete.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        pass


class ExecutionStatus(StrEnum):
    """Strict execution state machine."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"
    BLOCKED = "blocked"


# Valid state transitions — any transition not in this set is illegal.
VALID_TRANSITIONS: dict[ExecutionStatus, frozenset[ExecutionStatus]] = {
    ExecutionStatus.PENDING: frozenset({
        ExecutionStatus.RUNNING,
        ExecutionStatus.BLOCKED,
        ExecutionStatus.SKIPPED,
    }),
    ExecutionStatus.RUNNING: frozenset({
        ExecutionStatus.SUCCESS,
        ExecutionStatus.FAILED,
        ExecutionStatus.TIMEOUT,
        ExecutionStatus.RETRYING,
    }),
    ExecutionStatus.RETRYING: frozenset({
        ExecutionStatus.RUNNING,
        ExecutionStatus.FAILED,
    }),
    ExecutionStatus.SUCCESS: frozenset(),     # terminal
    ExecutionStatus.FAILED: frozenset(),      # terminal
    ExecutionStatus.TIMEOUT: frozenset(),     # terminal
    ExecutionStatus.BLOCKED: frozenset(),     # terminal
    ExecutionStatus.SKIPPED: frozenset(),     # terminal
}


class StateTransition(BaseModel):
    """Immutable audit record of a single state transition."""

    task_id: str
    from_status: ExecutionStatus
    to_status: ExecutionStatus
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    reason: str = ""


class TaskState(BaseModel):
    """
    Complete execution state for a single task.

    This is the source of truth. Every field must be accurate at all times.
    """

    id: str = Field(..., description="Unique task identifier.")
    task: str = Field(..., description="Task name / intent.")
    status: ExecutionStatus = Field(
        default=ExecutionStatus.PENDING,
        description="Current execution status.",
    )
    dependencies: list[str] = Field(
        default_factory=list,
        description="Task names this task depends on.",
    )
    retries: int = Field(
        default=0,
        ge=0,
        description="Number of retries attempted so far.",
    )
    max_retries: int = Field(
        default=2,
        ge=0,
        description="Maximum retry attempts allowed.",
    )
    timeout: float = Field(
        default=30.0,
        gt=0,
        description="Maximum wall-clock seconds for this task including retries.",
    )
    started_at: datetime | None = Field(
        default=None,
        description="UTC timestamp when execution began.",
    )
    completed_at: datetime | None = Field(
        default=None,
        description="UTC timestamp when execution ended.",
    )
    error: str | None = Field(
        default=None,
        description="Error message if status is FAILED or TIMEOUT.",
    )
    result_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Execution result data.",
    )
    priority: int = Field(
        default=1,
        ge=1,
        description="Execution priority (1 = first).",
    )
