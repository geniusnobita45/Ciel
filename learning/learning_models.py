"""
Ciel — Learning Models (Phase 6)

All models: frozen, typed, deterministic, replayable.
Recommendations only. Never decisions. Never mutations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PatternType(str, Enum):
    REPEATED_FAILURE = "REPEATED_FAILURE"
    SUCCESS_DECAY = "SUCCESS_DECAY"
    RETRY_LOOP = "RETRY_LOOP"
    CONFIDENCE_INFLATION = "CONFIDENCE_INFLATION"
    CONTRADICTION_TREND = "CONTRADICTION_TREND"
    TEMPORAL_CORRELATION = "TEMPORAL_CORRELATION"
    SYNTHETIC_OVERESTIMATE = "SYNTHETIC_OVERESTIMATE"
    STALE_DEPENDENCY = "STALE_DEPENDENCY"


class DriftType(str, Enum):
    CONTRADICTION_FREQUENCY = "CONTRADICTION_FREQUENCY"
    CONFIDENCE_INFLATION = "CONFIDENCE_INFLATION"
    STALE_MEMORY_GROWTH = "STALE_MEMORY_GROWTH"
    REFUSAL_RATE_INCREASE = "REFUSAL_RATE_INCREASE"
    ASYMMETRIC_CONTRADICTION = "ASYMMETRIC_CONTRADICTION"
    RETRY_ESCALATION = "RETRY_ESCALATION"


class RecommendationType(str, Enum):
    ESCALATE_EARLIER = "ESCALATE_EARLIER"
    CHANGE_RETRY_STRATEGY = "CHANGE_RETRY_STRATEGY"
    APPLY_CONFIDENCE_PENALTY = "APPLY_CONFIDENCE_PENALTY"
    SURFACE_CONTRADICTION = "SURFACE_CONTRADICTION"
    ALTERNATE_TOOL = "ALTERNATE_TOOL"
    REDUCE_RETRY_BUDGET = "REDUCE_RETRY_BUDGET"
    INCREASE_MONITORING = "INCREASE_MONITORING"
    FLAG_STALE_EVIDENCE = "FLAG_STALE_EVIDENCE"


class RecommendationStatus(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"


class RetryClassification(str, Enum):
    RETRY_WORTHY = "RETRY_WORTHY"
    NOT_RETRY_WORTHY = "NOT_RETRY_WORTHY"
    ESCALATE_INSTEAD = "ESCALATE_INSTEAD"


# ── Pattern Report ───────────────────────────────────────────

@dataclass(frozen=True)
class DetectedPattern:
    pattern_type: PatternType
    intent: str
    description: str
    occurrence_count: int
    confidence_in_pattern: float  # 0.0-1.0, how sure we are this is real
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PatternReport:
    patterns: tuple[DetectedPattern, ...]
    total_records_analyzed: int
    analysis_window_days: float
    rationale: str


# ── Strategy Recommendation ──────────────────────────────────

@dataclass(frozen=True)
class StrategyRecommendation:
    recommendation_type: RecommendationType
    target_intent: str
    rationale: str
    evidence_basis: str
    constitutional_basis: str
    confidence_in_recommendation: float
    refusal_conditions: tuple[str, ...]


# ── Drift Alert ──────────────────────────────────────────────

@dataclass(frozen=True)
class DriftAlert:
    drift_type: DriftType
    severity: str  # LOW | MEDIUM | HIGH | CRITICAL
    description: str
    metric_value: float
    threshold: float
    rationale: str


@dataclass(frozen=True)
class DriftReport:
    alerts: tuple[DriftAlert, ...]
    healthy: bool
    rationale: str


# ── Retry Assessment ─────────────────────────────────────────

@dataclass(frozen=True)
class RetryAssessment:
    classification: RetryClassification
    is_loop: bool
    consecutive_failures: int
    has_new_evidence: bool
    recommended_action: str
    rationale: str


# ── Decay Result ─────────────────────────────────────────────

@dataclass(frozen=True)
class DecayAssessment:
    memory_id: str
    original_confidence: float
    decayed_confidence: float
    age_days: float
    is_stale: bool
    rationale: str


# ── Full Recommendation ─────────────────────────────────────

@dataclass(frozen=True)
class LearningRecommendation:
    recommendations: tuple[StrategyRecommendation, ...]
    patterns_detected: int
    drift_alerts: int
    constitutional_valid: bool
    gate_rationale: str


# ── Gate Validation Result ───────────────────────────────────

@dataclass(frozen=True)
class LearningGateResult:
    approved: bool
    rejected_reason: str | None
    violations: tuple[str, ...]
    rationale: str
