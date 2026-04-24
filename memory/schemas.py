"""
Ciel — Memory Schemas

Defines the data structures for the memory layer:
MemoryRecord, PlanContext, MemoryQuery, WriteGateDecision.

Every field exists for a documented reason.
No placeholder fields. No vague schema.

Phase 4.0.2 specification compliance:
- [C1] memory_id UNIQUE enforced at DB level
- [C2] trace_source distinguishes full vs synthetic traces
- [C3] PlanContext mandatory for multi-step task records
- [H3] memory_type assignment: BLOCKED/SKIPPED → episodic, never failure
- [R6] version auto-incremented, never user-supplied
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        pass


# ── Memory Type Classification ──────────────────────────────

class MemoryType(StrEnum):
    """Strict classification of memory records."""

    EPISODIC = "episodic"
    PROCEDURAL = "procedural"
    FAILURE = "failure"
    CORRECTION = "correction"
    PREFERENCE = "preference"
    TEMPORAL = "temporal"
    REFLECTION = "reflection"


# ── Trace Source ─────────────────────────────────────────────

class TraceSource(StrEnum):
    """Origin of the execution trace evidence.

    [C2] Single-step executions produce synthetic traces.
    Multi-step executions produce full StateManager traces.
    """

    STATE_MANAGER_FULL = "state_manager_full"
    SINGLE_STEP_SYNTHETIC = "single_step_synthetic"


# ── Allowed Terminal Statuses in Memory ──────────────────────

ALLOWED_MEMORY_STATUSES: frozenset[str] = frozenset({
    "success",
    "failed",
    "timeout",
    "blocked",
    "skipped",
})

# Statuses that NEVER enter memory — ephemeral execution states
FORBIDDEN_MEMORY_STATUSES: frozenset[str] = frozenset({
    "running",
    "pending",
    "retrying",
    "error",              # un-normalized
    "permission_denied",  # un-normalized
})


# ── Plan Context ─────────────────────────────────────────────

class PlanContext(BaseModel):
    """[C3] Parent plan metadata attached to every task record
    from a multi-step execution.

    Required for:
    - Distinguishing standalone success from success-in-failed-plan
    - Preventing procedural memory derivation from partial-plan survivorship
    - Retrieval ranking penalty for successes inside failed plans
    """

    plan_request_id: str = Field(
        ...,
        description="The request_id of the parent multi-step plan.",
    )
    total_steps: int = Field(
        ...,
        ge=1,
        description="How many tasks were in the plan.",
    )
    completed_steps: int = Field(
        ...,
        ge=0,
        description="How many tasks succeeded.",
    )
    plan_status: str = Field(
        ...,
        description=(
            "Aggregate plan outcome: 'success' or 'failed'. "
            "A task may be final_status='success' inside a "
            "plan_status='failed' plan."
        ),
    )

    @field_validator("plan_status")
    @classmethod
    def validate_plan_status(cls, v: str) -> str:
        if v not in ("success", "failed"):
            raise ValueError(
                f"plan_status must be 'success' or 'failed', got '{v}'"
            )
        return v


# ── Memory Record ────────────────────────────────────────────

class MemoryRecord(BaseModel):
    """Immutable-core memory record. The atomic unit of CIEL's memory.

    This record is append-only at the storage layer.
    Records are never deleted — only superseded via correction chains.

    Every field is justified in the Phase 4.0.2 specification.
    """

    # ── Identity ─────────────────────────────────────────────
    memory_id: str = Field(
        ...,
        description=(
            "Globally unique, deterministic. "
            "Derived from request_id + task_id. "
            "Protected by SQLite UNIQUE constraint. [C1]"
        ),
    )
    version: int = Field(
        default=1,
        ge=1,
        description=(
            "Correction chain version. v1 = original, v2+ = corrections. "
            "Auto-incremented by system, NEVER user-supplied. [R6]"
        ),
    )

    # ── Provenance ───────────────────────────────────────────
    request_id: str = Field(
        ...,
        min_length=1,
        description="Links back to the originating API request.",
    )
    task_id: str = Field(
        ...,
        min_length=1,
        description="Links to the specific task within a plan.",
    )
    task_name: str = Field(
        ...,
        min_length=1,
        description="Human-readable task identity (e.g., 'organize_files').",
    )
    intent: str = Field(
        ...,
        min_length=1,
        description="The classified intent. Required for procedural memory.",
    )
    original_command: str = Field(
        ...,
        min_length=1,
        description="The user's raw command string.",
    )

    # ── Outcome ──────────────────────────────────────────────
    final_status: str = Field(
        ...,
        description=(
            "Terminal execution status. "
            "ONLY: success, failed, timeout, blocked, skipped. "
            "NEVER: error, permission_denied, running, pending, retrying."
        ),
    )
    execution_summary: str = Field(
        ...,
        description="Human-readable description of what happened.",
    )
    structured_outcome: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Actual execution result data (e.g., {'files_moved': 42}). "
            "Required for contradiction detection."
        ),
    )
    failure_reason: str | None = Field(
        default=None,
        description="If final_status != success, explains WHY.",
    )
    error_code: str | None = Field(
        default=None,
        description="Machine-readable error classification.",
    )
    retries: int = Field(
        default=0,
        ge=0,
        description="Number of retries attempted.",
    )
    duration_ms: int = Field(
        default=0,
        ge=0,
        description="Total wall-clock execution time in milliseconds.",
    )

    # ── Confidence ───────────────────────────────────────────
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description=(
            "How much CIEL should trust this record. "
            "1.0 = verified execution with full trace. "
            "0.0 = invalidated / superseded."
        ),
    )
    confidence_basis: str = Field(
        ...,
        description=(
            "Explains WHERE the confidence score came from. "
            "Values: full_trace_verified, single_step_synthetic, "
            "user_correction, behavioral_inference, "
            "direct_observation, pattern_analysis, "
            "success_in_failed_plan, blocked_not_executed."
        ),
    )

    # ── Temporal ─────────────────────────────────────────────
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When this record was written to memory.",
    )
    executed_at: datetime = Field(
        ...,
        description="When the actual execution happened.",
    )
    updated_at: datetime | None = Field(
        default=None,
        description="When this record was last touched. None = original write.",
    )
    expires_at: datetime | None = Field(
        default=None,
        description="Optional TTL. None = never expires.",
    )

    # ── Lineage ──────────────────────────────────────────────
    source_trace_refs: list[str] = Field(
        default_factory=list,
        description=(
            "StateTransition references that prove this record. "
            "The evidence chain."
        ),
    )
    trace_source: str = Field(
        ...,
        description=(
            "'state_manager_full' or 'single_step_synthetic'. [C2] "
            "Distinguishes full-trace from synthetic-trace records."
        ),
    )
    supersedes: str | None = Field(
        default=None,
        description="memory_id of the record this one replaces.",
    )
    superseded_by: str | None = Field(
        default=None,
        description="memory_id of the record that replaced this one.",
    )

    # ── Safety ───────────────────────────────────────────────
    contradiction_markers: list[str] = Field(
        default_factory=list,
        description="memory_ids that this record potentially contradicts.",
    )
    stale: bool = Field(
        default=False,
        description="Marked when record is too old to trust.",
    )
    memory_type: str = Field(
        ...,
        description=(
            "Classification: episodic, procedural, failure, correction, "
            "preference, temporal, reflection. "
            "BLOCKED/SKIPPED → episodic, NEVER failure. [H3]"
        ),
    )
    is_plan_level: bool = Field(
        default=False,
        description="True for aggregate plan records, false for task records.",
    )
    plan_context: PlanContext | None = Field(
        default=None,
        description=(
            "[C3] MANDATORY for task-level records from multi-step plans. "
            "None for single-step or plan-level records."
        ),
    )

    # ── Validators ───────────────────────────────────────────

    @field_validator("final_status")
    @classmethod
    def validate_final_status(cls, v: str) -> str:
        if v not in ALLOWED_MEMORY_STATUSES:
            raise ValueError(
                f"final_status must be one of {ALLOWED_MEMORY_STATUSES}, "
                f"got '{v}'. Non-terminal and un-normalized statuses "
                f"are forbidden in memory."
            )
        return v

    @field_validator("memory_type")
    @classmethod
    def validate_memory_type(cls, v: str) -> str:
        valid = {e.value for e in MemoryType}
        if v not in valid:
            raise ValueError(
                f"memory_type must be one of {valid}, got '{v}'"
            )
        return v

    @field_validator("trace_source")
    @classmethod
    def validate_trace_source(cls, v: str) -> str:
        valid = {e.value for e in TraceSource}
        if v not in valid:
            raise ValueError(
                f"trace_source must be one of {valid}, got '{v}'"
            )
        return v


# ── Memory ID Derivation ────────────────────────────────────

def derive_memory_id(request_id: str, task_id: str) -> str:
    """Deterministic, unique memory ID for task-level records."""
    return f"mem::{request_id}::{task_id}"


def derive_plan_memory_id(request_id: str) -> str:
    """Deterministic, unique memory ID for plan-level records."""
    return f"mem::{request_id}::plan"


# ── Memory Query ─────────────────────────────────────────────

class MemoryQuery(BaseModel):
    """Query parameters for memory retrieval."""

    intent: str | None = Field(
        default=None,
        description="Match by classified intent.",
    )
    task_name: str | None = Field(
        default=None,
        description="Match by task name.",
    )
    request_id: str | None = Field(
        default=None,
        description="Exact request correlation.",
    )
    memory_type: str | None = Field(
        default=None,
        description="Filter by memory type.",
    )
    min_confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Minimum confidence threshold.",
    )
    include_stale: bool = Field(
        default=False,
        description="Whether to return stale records.",
    )
    include_superseded: bool = Field(
        default=False,
        description="Whether to return old versions.",
    )
    limit: int = Field(
        default=50,
        ge=1,
        le=500,
        description="Maximum results.",
    )
    since: datetime | None = Field(
        default=None,
        description="Temporal filter — records created after this time.",
    )


# ── Write Gate Decision ──────────────────────────────────────

class WriteGateDecision(BaseModel):
    """Result of the write gate validation.

    If allowed=False, rejection_reasons contains every
    failed precondition. No partial writes permitted.
    """

    allowed: bool = Field(
        ...,
        description="True if ALL preconditions passed.",
    )
    rejection_reasons: list[str] = Field(
        default_factory=list,
        description="Empty if allowed. Contains every failed check if not.",
    )
