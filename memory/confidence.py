"""
Ciel — Confidence Engine (H2-Safe)

The system that decides whether memory is trustworthy enough
to influence future execution.

H2 INVARIANT: Confidence must be:
- BOUNDED:              [0.0, 1.0], always
- DETERMINISTIC:        same input → same output, always
- RECOVERABLE:          execution evidence can increase confidence
- NON-SELF-REINFORCING: retrieval, reads, ranking NEVER change confidence

This module contains ONLY pure, stateless, deterministic functions.
No async. No IO. No store dependency (except optional recompute helper).
No randomness. No hidden mutation.

Confidence changes are EXPLAINABLE:
every output includes a human-readable reason string.

Phase 4.0.2 compliance:
- [H2] All 9 sub-requirements enforced
- No hidden ML, no black box, no similarity-based inference
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from architecture.guard import ConstitutionalGuard
from utils.logger import get_logger

logger = get_logger("memory.confidence")


# ── Constants (All deterministic, all documented) ────────────

# Initial confidence by final execution status.
# Ordering invariant: SUCCESS > FAILED/TIMEOUT > BLOCKED/SKIPPED
# These align with write_gate._initial_confidence Phase 4.1 values
# for the same statuses, but this module is the canonical source
# for recomputation.

INITIAL_SCORES: dict[str, float] = {
    "success": 0.90,
    "failed": 0.80,
    "timeout": 0.80,
    "blocked": 0.50,
    "skipped": 0.50,
}

# Trace source adjustments (applied to initial score)
TRACE_ADJUSTMENTS: dict[str, float] = {
    "state_manager_full": 0.10,       # Full trace → +0.10 (max 1.0)
    "single_step_synthetic": 0.00,    # Synthetic trace → no bonus
}

# Time decay: linear, bounded, deterministic
DAILY_DECAY_RATE: float = 0.005
DECAY_FLOOR: float = 0.10   # Memory never becomes mathematically invisible

# Contradiction penalty
CONTRADICTION_PENALTY: float = 0.20  # Per contradiction marker

# Superseded collapse target
SUPERSEDED_CONFIDENCE: float = 0.01  # Nearly irrelevant, never deleted

# Recovery parameters
RECOVERY_PER_CONFIRMATION: float = 0.05  # Per confirming execution
RECOVERY_CEILING: float = 0.95           # Recovery NEVER reaches 1.0
RECOVERY_MINIMUM_CONFIDENCE: float = 0.10  # Below this, recovery is allowed

# Success in failed plan cap
FAILED_PLAN_CAP: float = 0.60


# ── Confidence Result ────────────────────────────────────────

@dataclass(frozen=True)
class ConfidenceResult:
    """Deterministic result of a confidence computation.

    Every result is explainable.
    'basis' answers: "why is this confidence value what it is?"
    'components' shows every factor that contributed.
    """

    confidence: float
    basis: str
    components: dict[str, float]

    def __post_init__(self):
        # Enforce bounds at construction — impossible to exceed
        if self.confidence < 0.0 or self.confidence > 1.0:
            object.__setattr__(
                self, "confidence",
                max(0.0, min(1.0, self.confidence)),
            )


# ── Clamping ─────────────────────────────────────────────────

def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """Clamp a value to [lo, hi]. Deterministic, pure."""
    return max(lo, min(hi, value))


# ── Confidence Engine ────────────────────────────────────────

class ConfidenceEngine:
    """Pure deterministic confidence scoring.

    All methods are stateless. No IO. No side effects.
    Same input → same output. Always.

    FORBIDDEN sources of confidence increase:
    ❌ retrieval
    ❌ reflection
    ❌ repeated reads
    ❌ ranking position
    ❌ access count
    ❌ user prompting
    ❌ similarity inference

    PERMITTED confidence increase:
    ✅ execution-backed evidence (same intent, same outcome)
    """

    # ── Initial Score ────────────────────────────────────────

    @staticmethod
    def initial_score(
        final_status: str,
        trace_source: str,
        plan_status: str | None = None,
    ) -> ConfidenceResult:
        """Compute initial confidence for a fresh memory record.

        Parameters:
            final_status: Terminal status (success, failed, timeout, blocked, skipped)
            trace_source: 'state_manager_full' or 'single_step_synthetic'
            plan_status: If this record is from a multi-step plan, the plan's status

        Returns:
            ConfidenceResult with initial confidence, basis, and components.
        """
        # Base score from status
        base = INITIAL_SCORES.get(final_status, 0.50)

        # Trace quality adjustment
        trace_bonus = TRACE_ADJUSTMENTS.get(trace_source, 0.0)

        # Cap for success in failed plan [C3-adjacent]
        if (
            plan_status == "failed"
            and final_status == "success"
        ):
            score = _clamp(min(base + trace_bonus, FAILED_PLAN_CAP))
            return ConfidenceResult(
                confidence=score,
                basis="success_in_failed_plan",
                components={
                    "base": base,
                    "trace_bonus": trace_bonus,
                    "plan_cap": FAILED_PLAN_CAP,
                },
            )

        score = _clamp(base + trace_bonus)

        # Determine basis
        if trace_source == "state_manager_full" and final_status == "success":
            basis = "full_trace_verified"
        elif trace_source == "single_step_synthetic":
            basis = "single_step_synthetic"
        elif final_status in ("failed", "timeout"):
            basis = "failure_trace_verified"
        elif final_status in ("blocked", "skipped"):
            basis = "blocked_not_executed"
        else:
            basis = "initial_score"

        return ConfidenceResult(
            confidence=score,
            basis=basis,
            components={"base": base, "trace_bonus": trace_bonus},
        )

    # ── Time Decay ───────────────────────────────────────────

    @staticmethod
    def apply_decay(
        current_confidence: float,
        executed_at: datetime,
        now: datetime,
    ) -> ConfidenceResult:
        """Apply time-based decay to confidence.

        Linear decay at DAILY_DECAY_RATE per day since execution.
        Floored at DECAY_FLOOR — memory never becomes invisible.

        Parameters:
            current_confidence: The confidence before decay.
            executed_at: When the original execution happened.
            now: Current timestamp (caller-supplied for determinism).

        Returns:
            ConfidenceResult with decayed confidence.
        """
        if now <= executed_at:
            return ConfidenceResult(
                confidence=current_confidence,
                basis="no_decay_future_timestamp",
                components={"days_elapsed": 0.0, "decay": 0.0},
            )

        days_elapsed = (now - executed_at).total_seconds() / 86400.0
        decay = days_elapsed * DAILY_DECAY_RATE
        decayed = current_confidence - decay

        result = _clamp(decayed, lo=DECAY_FLOOR)

        return ConfidenceResult(
            confidence=result,
            basis="time_decay",
            components={
                "days_elapsed": round(days_elapsed, 2),
                "decay_rate": DAILY_DECAY_RATE,
                "total_decay": round(decay, 4),
                "pre_decay": current_confidence,
                "floor_applied": result == DECAY_FLOOR and decayed < DECAY_FLOOR,
            },
        )

    # ── Contradiction Penalty ────────────────────────────────

    @staticmethod
    def apply_contradiction_penalty(
        current_confidence: float,
        contradiction_count: int,
    ) -> ConfidenceResult:
        """Apply penalty for contradicting records.

        Each contradiction reduces confidence by CONTRADICTION_PENALTY.
        Multiple contradictions stack.
        Clamped to [0.0, 1.0].

        Parameters:
            current_confidence: Confidence before penalty.
            contradiction_count: Number of contradiction markers.

        Returns:
            ConfidenceResult with penalized confidence.
        """
        if contradiction_count <= 0:
            return ConfidenceResult(
                confidence=current_confidence,
                basis="no_contradictions",
                components={"contradiction_count": 0, "penalty": 0.0},
            )

        total_penalty = contradiction_count * CONTRADICTION_PENALTY
        penalized = current_confidence - total_penalty

        result = _clamp(penalized)

        return ConfidenceResult(
            confidence=result,
            basis="contradiction_penalty",
            components={
                "contradiction_count": contradiction_count,
                "penalty_per": CONTRADICTION_PENALTY,
                "total_penalty": total_penalty,
                "pre_penalty": current_confidence,
            },
        )

    # ── Superseded Collapse ──────────────────────────────────

    @staticmethod
    def collapse_superseded(
        current_confidence: float,
        is_superseded: bool,
    ) -> ConfidenceResult:
        """Collapse confidence for superseded records.

        Superseded records are nearly irrelevant (0.01).
        Not zero — still queryable for audit.
        Not deleted — append-only invariant.

        Parameters:
            current_confidence: Confidence before collapse.
            is_superseded: True if record.superseded_by is not None.

        Returns:
            ConfidenceResult with collapsed confidence.
        """
        if not is_superseded:
            return ConfidenceResult(
                confidence=current_confidence,
                basis="not_superseded",
                components={"superseded": False},
            )

        return ConfidenceResult(
            confidence=SUPERSEDED_CONFIDENCE,
            basis="superseded_collapse",
            components={
                "superseded": True,
                "pre_collapse": current_confidence,
                "target": SUPERSEDED_CONFIDENCE,
            },
        )

    # ── Recovery ─────────────────────────────────────────────

    @staticmethod
    def apply_recovery(
        current_confidence: float,
        confirming_status: str,
        confirming_outcome: dict[str, Any],
        existing_status: str,
        existing_outcome: dict[str, Any],
    ) -> ConfidenceResult:
        """Apply execution-backed recovery.

        Recovery is ONLY allowed when:
        1. Confirming execution has SAME intent (checked by caller)
        2. Both are 'success'
        3. Structured outcomes MATCH
        4. Result is capped at RECOVERY_CEILING (0.95)

        FORBIDDEN recovery sources:
        ❌ retrieval alone
        ❌ reflection
        ❌ repeated reads
        ❌ ranking position

        Parameters:
            current_confidence: Current confidence of the existing record.
            confirming_status: Status of the confirming execution.
            confirming_outcome: Structured outcome of confirming execution.
            existing_status: Status of the existing record.
            existing_outcome: Structured outcome of existing record.

        Returns:
            ConfidenceResult with recovered confidence (or unchanged).
        """
        # Recovery requires both to be successful
        if confirming_status != "success" or existing_status != "success":
            return ConfidenceResult(
                confidence=current_confidence,
                basis="recovery_denied_not_both_success",
                components={
                    "confirming_status": confirming_status,
                    "existing_status": existing_status,
                },
            )

        # Recovery requires matching outcomes
        if confirming_outcome != existing_outcome:
            return ConfidenceResult(
                confidence=current_confidence,
                basis="recovery_denied_outcome_mismatch",
                components={
                    "confirming_outcome_keys": list(confirming_outcome.keys()),
                    "existing_outcome_keys": list(existing_outcome.keys()),
                },
            )

        # Apply recovery, capped at ceiling
        recovered = current_confidence + RECOVERY_PER_CONFIRMATION
        result = _clamp(recovered, hi=RECOVERY_CEILING)

        return ConfidenceResult(
            confidence=result,
            basis="execution_backed_recovery",
            components={
                "pre_recovery": current_confidence,
                "recovery_amount": RECOVERY_PER_CONFIRMATION,
                "ceiling": RECOVERY_CEILING,
                "ceiling_applied": recovered > RECOVERY_CEILING,
            },
        )

    # ── Full Recompute ───────────────────────────────────────

    @staticmethod
    def recompute(
        *,
        final_status: str,
        trace_source: str,
        executed_at: datetime,
        now: datetime,
        contradiction_count: int,
        is_superseded: bool,
        plan_status: str | None = None,
    ) -> ConfidenceResult:
        """Full deterministic confidence recomputation.

        Applies all factors in priority order:
        1. Superseded collapse (dominates everything)
        2. Initial score
        3. Time decay
        4. Contradiction penalty

        This is the canonical recompute function.
        Same inputs → same output. Always.

        Parameters:
            final_status: Terminal execution status.
            trace_source: Trace evidence quality.
            executed_at: When execution happened.
            now: Current timestamp (caller-supplied for determinism).
            contradiction_count: Number of contradiction markers.
            is_superseded: Whether record has been superseded.
            plan_status: If from multi-step plan, the plan's status.

        Returns:
            ConfidenceResult with fully recomputed confidence.
        """
        engine = ConfidenceEngine

        # 1. Superseded dominates — nothing else matters
        if is_superseded:
            return ConfidenceResult(
                confidence=SUPERSEDED_CONFIDENCE,
                basis="superseded_collapse",
                components={
                    "superseded": True,
                    "target": SUPERSEDED_CONFIDENCE,
                    "reason": "Superseded records have near-zero confidence.",
                },
            )

        # 2. Initial score
        initial = engine.initial_score(
            final_status, trace_source, plan_status,
        )
        score = initial.confidence

        # 3. Time decay
        decay_result = engine.apply_decay(score, executed_at, now)
        score = decay_result.confidence

        # 4. Contradiction penalty
        contradiction_result = engine.apply_contradiction_penalty(
            score, contradiction_count,
        )
        score = contradiction_result.confidence

        # 5. Final clamp + H2 guard
        score = _clamp(score)
        ConstitutionalGuard.enforce_bounds(score, 0.0, 1.0, "H2")

        # Build explainable basis
        parts: list[str] = [initial.basis]
        if decay_result.components.get("total_decay", 0) > 0:
            parts.append(
                f"decay_{decay_result.components['days_elapsed']}d"
            )
        if contradiction_count > 0:
            parts.append(f"contradictions_{contradiction_count}")

        return ConfidenceResult(
            confidence=score,
            basis="+".join(parts),
            components={
                "initial": initial.confidence,
                "initial_basis": initial.basis,
                "after_decay": decay_result.confidence,
                "days_elapsed": decay_result.components.get(
                    "days_elapsed", 0,
                ),
                "after_contradiction": contradiction_result.confidence,
                "contradiction_count": contradiction_count,
                "final": score,
            },
        )
