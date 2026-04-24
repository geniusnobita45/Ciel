"""
Ciel — Recovery Models (Phase 7)

All models: frozen, typed, deterministic, replayable, rationale-bearing.
Every model includes constitutional basis, rationale, and evidence.
No anonymous decisions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── Failure Types ────────────────────────────────────────────

class FailureType(str, Enum):
    TRANSIENT = "TRANSIENT_FAILURE"
    PERMISSION = "PERMISSION_FAILURE"
    STATE_DIVERGENCE = "STATE_DIVERGENCE"
    ROLLBACK_FAILURE = "ROLLBACK_FAILURE"
    DEPENDENCY = "DEPENDENCY_FAILURE"
    CONTRADICTION = "CONTRADICTION_FAILURE"
    IRREVERSIBLE_DAMAGE = "IRREVERSIBLE_DAMAGE"
    CONSTITUTIONAL = "CONSTITUTIONAL_FAILURE"


class RollbackStatus(str, Enum):
    VERIFIED_SAFE = "VERIFIED_SAFE"
    PARTIAL_ONLY = "PARTIAL_ONLY"
    UNVERIFIED = "UNVERIFIED"
    IMPOSSIBLE = "IMPOSSIBLE"


class RecoveryStrategy(str, Enum):
    ROLLBACK = "ROLLBACK"
    COMPENSATION = "COMPENSATION"
    ESCALATE = "ESCALATE"
    REFUSE = "REFUSE"
    OPERATOR_OVERRIDE_REQUIRED = "OPERATOR_OVERRIDE_REQUIRED"
    RETRY_WITH_EVIDENCE = "RETRY_WITH_EVIDENCE"


class RecoveryVerdict(str, Enum):
    ALLOW = "ALLOW"
    REFUSE = "REFUSE"
    ESCALATE = "ESCALATE"
    BLOCK = "BLOCK"


# ── Failure Event ────────────────────────────────────────────

@dataclass(frozen=True)
class FailureEvent:
    step_index: int
    step_name: str
    error_type: str
    error_message: str
    pre_state: dict[str, Any] = field(default_factory=dict)
    post_state: dict[str, Any] = field(default_factory=dict)
    checkpoint_id: str | None = None
    is_irreversible_step: bool = False
    has_external_side_effect: bool = False
    retry_count: int = 0


# ── Failure Classification ───────────────────────────────────

@dataclass(frozen=True)
class FailureClassification:
    failure_type: FailureType
    severity: str  # LOW | MEDIUM | HIGH | CRITICAL | SUPREME
    is_recoverable: bool
    retry_eligible: bool
    requires_escalation: bool
    rationale: str
    evidence: dict[str, Any] = field(default_factory=dict)


# ── Rollback Assessment ──────────────────────────────────────

@dataclass(frozen=True)
class RollbackAssessment:
    status: RollbackStatus
    checkpoint_valid: bool
    restoration_viable: bool
    rollback_atomic: bool
    dependencies_consistent: bool
    irreversible_subset: tuple[str, ...] = ()
    blast_radius: int = 0
    rationale: str = ""
    constitutional_basis: str = ""


# ── Compensation Plan ────────────────────────────────────────

@dataclass(frozen=True)
class CompensationPlan:
    actions: tuple[str, ...]
    requires_permission: bool
    requires_checkpoint: bool
    requires_simulation: bool
    safer_than_rollback: bool
    blast_radius: int
    rationale: str
    constitutional_basis: str
    refusal_conditions: tuple[str, ...]


# ── Recovery Plan ────────────────────────────────────────────

@dataclass(frozen=True)
class RecoveryPlan:
    strategy: RecoveryStrategy
    rollback: RollbackAssessment | None
    compensation: CompensationPlan | None
    requires_operator: bool
    rationale: str
    evidence: dict[str, Any] = field(default_factory=dict)
    constitutional_basis: str = ""


# ── Recovery Decision ────────────────────────────────────────

@dataclass(frozen=True)
class RecoveryDecision:
    verdict: RecoveryVerdict
    plan: RecoveryPlan | None
    failure: FailureClassification
    refusal_reason: str | None = None
    escalation_triggers: tuple[str, ...] = ()
    rationale: str = ""
    constitutional_basis: str = ""


# ── Recovery Execution Result ────────────────────────────────

@dataclass(frozen=True)
class RecoveryExecutionResult:
    executed: bool
    strategy_used: RecoveryStrategy
    rollback_succeeded: bool | None
    compensation_succeeded: bool | None
    state_after_recovery: dict[str, Any] = field(default_factory=dict)
    rationale: str = ""
    replay_data: dict[str, Any] = field(default_factory=dict)


# ── Recovery Audit Record ────────────────────────────────────

@dataclass(frozen=True)
class RecoveryAuditRecord:
    failure_event: FailureEvent
    classification: FailureClassification
    rollback_assessment: RollbackAssessment | None
    compensation_plan: CompensationPlan | None
    recovery_plan: RecoveryPlan
    decision: RecoveryDecision
    execution_result: RecoveryExecutionResult | None
    operator_override: bool = False
    override_reason: str | None = None
    rationale: str = ""
