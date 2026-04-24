"""
Ciel — Internal Task Schemas

Defines the data structures that flow between internal layers:
Classifier → Executor → Agent → Skill.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from config.constants import TaskStatus


# ── Task Payload (Classifier → Executor) ─────────────────────

class TaskPayload(BaseModel):
    """Structured task produced by the Command Classifier."""

    task_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique task identifier.",
    )
    request_id: str = Field(
        ...,
        description="Client-supplied request ID for correlation and idempotency.",
    )
    raw_command: str = Field(
        ...,
        description="Original user command string.",
    )
    intent: str = Field(
        ...,
        description="Classified intent name (e.g., 'organize_files').",
    )
    agent: str = Field(
        ...,
        description="Target agent key from the agent registry.",
    )
    skill: str = Field(
        ...,
        description="Target skill key from the skill registry.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Skill-specific parameters.",
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Classification confidence (rule-based = 1.0).",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the task was created.",
    )


# ── Skill Result (Skill → Agent) ────────────────────────────

class SkillResult(BaseModel):
    """Outcome of an atomic skill execution."""

    skill: str = Field(..., description="Skill that produced this result.")
    status: TaskStatus = Field(..., description="Execution status.")
    message: str = Field(
        default="",
        description="Human-readable summary of what happened.",
    )
    data: dict[str, Any] = Field(
        default_factory=dict,
        description="Skill-specific output data.",
    )
    error: str | None = Field(
        default=None,
        description="Error message if status is not SUCCESS.",
    )
    duration_ms: int = Field(
        default=0,
        ge=0,
        description="Execution time in milliseconds.",
    )


# ── Agent Result (Agent → Executor) ─────────────────────────

class AgentResult(BaseModel):
    """Outcome of an agent handling a task (wraps SkillResult)."""

    agent: str = Field(..., description="Agent that handled the task.")
    skill: str = Field(..., description="Skill that was invoked.")
    task_id: str = Field(..., description="The originating task ID.")
    status: TaskStatus = Field(..., description="Execution status.")
    message: str = Field(
        default="",
        description="Human-readable summary from the skill.",
    )
    data: dict[str, Any] = Field(
        default_factory=dict,
        description="Result data from the skill.",
    )
    error: str | None = Field(
        default=None,
        description="Error message if status is not SUCCESS.",
    )
    error_code: str | None = Field(
        default=None,
        description="Standardised error code from ErrorCode enum.",
    )
    duration_ms: int = Field(
        default=0,
        ge=0,
        description="Total agent handling time in milliseconds.",
    )


# ── Execution Result (Executor → API) ───────────────────────

class ExecutionResult(BaseModel):
    """Final execution outcome returned to the API layer."""

    task_id: str = Field(..., description="The originating task ID.")
    request_id: str = Field(..., description="The originating request ID.")
    status: TaskStatus = Field(..., description="Final execution status.")
    message: str = Field(
        default="",
        description="Human-readable summary.",
    )
    data: dict[str, Any] = Field(
        default_factory=dict,
        description="Result data.",
    )
    error: str | None = Field(
        default=None,
        description="Error message if execution failed.",
    )
    error_code: str | None = Field(
        default=None,
        description="Standardised error code from ErrorCode enum.",
    )
    duration_ms: int = Field(
        default=0,
        ge=0,
        description="Total execution time in milliseconds.",
    )
