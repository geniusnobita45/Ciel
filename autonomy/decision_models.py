"""
Ciel — Autonomy Decision Models (Phase 5)

All models: frozen, typed, deterministic, replayable.
No mutable runtime state. No hidden authority.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── Risk Classes ─────────────────────────────────────────────

class RiskClass(str, Enum):
    SAFE_READ_ONLY = "SAFE_READ_ONLY"
    REVERSIBLE = "REVERSIBLE"
    IRREVERSIBLE = "IRREVERSIBLE"
    DESTRUCTIVE = "DESTRUCTIVE"
    EXTERNAL_SIDE_EFFECT = "EXTERNAL_SIDE_EFFECT"
    PERMISSION_SENSITIVE = "PERMISSION_SENSITIVE"


class UncertaintyLevel(str, Enum):
    CERTAIN = "CERTAIN"
    CONFIDENT = "CONFIDENT"
    UNCERTAIN = "UNCERTAIN"
    AMBIGUOUS = "AMBIGUOUS"
    UNKNOWN = "UNKNOWN"


class GateId(str, Enum):
    INTENT_VALIDATION = "INTENT_VALIDATION"
    PERMISSION_VALIDATION = "PERMISSION_VALIDATION"
    CONTRADICTION_CHECK = "CONTRADICTION_CHECK"
    CONFIDENCE_THRESHOLD = "CONFIDENCE_THRESHOLD"
    FAILURE_SIMULATION = "FAILURE_SIMULATION"
    ESCALATION_REVIEW = "ESCALATION_REVIEW"
    CONSTITUTIONAL_CHECK = "CONSTITUTIONAL_CHECK"


# ── Action Classification ────────────────────────────────────

@dataclass(frozen=True)
class ActionClassification:
    action_type: str
    risk_classes: tuple[RiskClass, ...]
    is_irreversible: bool
    requires_operator_visibility: bool
    requires_permission_validation: bool
    requires_simulation: bool
    min_confidence: float
    rationale: str


# ── Permission Decision ──────────────────────────────────────

@dataclass(frozen=True)
class PermissionDecision:
    granted: bool
    denied_reason: str | None
    required_scope: str
    rationale: str


# ── Safety Simulation Result ─────────────────────────────────

@dataclass(frozen=True)
class SafetySimulationResult:
    blast_radius: int
    rollback_exists: bool
    rollback_cost: str  # "low" | "moderate" | "high" | "impossible"
    dependency_risk: str  # "none" | "low" | "moderate" | "high"
    stale_memory_risk: bool
    contradiction_risk: bool
    safe_to_proceed: bool
    requires_escalation: bool
    rationale: str


# ── Escalation Decision ──────────────────────────────────────

@dataclass(frozen=True)
class EscalationDecision:
    must_escalate: bool
    triggered_by: tuple[str, ...]
    severity: str  # LOW | MEDIUM | HIGH | CRITICAL | SUPREME
    rationale: str


# ── Refusal Decision ─────────────────────────────────────────

@dataclass(frozen=True)
class RefusalDecision:
    must_refuse: bool
    reason: str
    refusal_code: str  # RF-01 through RF-05
    required_evidence: str
    alternative_actions: tuple[str, ...]
    rationale: str


# ── Gate Result ──────────────────────────────────────────────

@dataclass(frozen=True)
class GateResult:
    gate_id: GateId
    passed: bool
    reason: str
    evidence: dict[str, Any] = field(default_factory=dict)


# ── Execution Decision (Final) ───────────────────────────────

@dataclass(frozen=True)
class ExecutionDecision:
    allowed: bool
    blocked: bool
    escalated: bool
    refused: bool
    failed_gate: GateId | None
    rationale: str
    gate_results: tuple[GateResult, ...]
    classification: ActionClassification | None = None
    escalation: EscalationDecision | None = None
    refusal: RefusalDecision | None = None
    simulation: SafetySimulationResult | None = None
