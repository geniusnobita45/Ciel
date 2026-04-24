"""
Ciel — Phase 4.3 Tests: Confidence Engine (H2-Safe)

Test groups:
A. BOUNDS — confidence ∈ [0.0, 1.0], always
B. DECAY — time-based, floored, deterministic
C. CONTRADICTIONS — penalty stacking, dominance rules
D. RECOVERY — execution-backed only, capped
E. SAFETY — determinism, no hidden mutation, explainability
F. SUPERSEDED — collapse dominates everything
G. INITIAL SCORE — status ordering, trace adjustments
H. RECOMPUTE — full pipeline, end-to-end

All tests use fixed timestamps.
No randomness. No sleeps. No flaky time logic.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from memory.confidence import (
    CONTRADICTION_PENALTY,
    DAILY_DECAY_RATE,
    DECAY_FLOOR,
    FAILED_PLAN_CAP,
    INITIAL_SCORES,
    RECOVERY_CEILING,
    RECOVERY_PER_CONFIRMATION,
    SUPERSEDED_CONFIDENCE,
    TRACE_ADJUSTMENTS,
    ConfidenceEngine,
    ConfidenceResult,
    _clamp,
)


# ── Fixed Timestamps (deterministic) ────────────────────────

_T0 = datetime(2026, 4, 20, 12, 0, 0, tzinfo=timezone.utc)
_T1_DAY = _T0 + timedelta(days=1)
_T30_DAYS = _T0 + timedelta(days=30)
_T90_DAYS = _T0 + timedelta(days=90)
_T180_DAYS = _T0 + timedelta(days=180)
_T365_DAYS = _T0 + timedelta(days=365)


# ═════════════════════════════════════════════════════════════
# SECTION A — BOUNDS
# ═════════════════════════════════════════════════════════════


class TestBounds:
    """Confidence must ALWAYS be in [0.0, 1.0]."""

    def test_initial_never_exceeds_upper(self):
        """No initial score can exceed 1.0."""
        for status in INITIAL_SCORES:
            for trace in TRACE_ADJUSTMENTS:
                result = ConfidenceEngine.initial_score(status, trace)
                assert 0.0 <= result.confidence <= 1.0, (
                    f"OOB: status={status}, trace={trace}, "
                    f"conf={result.confidence}"
                )

    def test_initial_never_below_zero(self):
        """No initial score can be negative."""
        for status in INITIAL_SCORES:
            result = ConfidenceEngine.initial_score(status, "unknown_trace")
            assert result.confidence >= 0.0

    def test_decay_never_negative(self):
        """Even with extreme decay, confidence ≥ 0.0."""
        result = ConfidenceEngine.apply_decay(0.1, _T0, _T365_DAYS)
        assert result.confidence >= 0.0

    def test_decay_respects_floor(self):
        """Decay floored at DECAY_FLOOR, not zero."""
        result = ConfidenceEngine.apply_decay(0.5, _T0, _T365_DAYS)
        assert result.confidence >= DECAY_FLOOR

    def test_contradiction_never_negative(self):
        """Even with many contradictions, confidence ≥ 0.0."""
        result = ConfidenceEngine.apply_contradiction_penalty(0.3, 10)
        assert result.confidence >= 0.0

    def test_recovery_never_exceeds_ceiling(self):
        """Recovery capped at RECOVERY_CEILING, never 1.0."""
        result = ConfidenceEngine.apply_recovery(
            0.93, "success", {"a": 1}, "success", {"a": 1},
        )
        assert result.confidence <= RECOVERY_CEILING
        assert result.confidence < 1.0

    def test_superseded_never_zero(self):
        """Superseded is 0.01, not 0.0 (still queryable)."""
        result = ConfidenceEngine.collapse_superseded(0.9, True)
        assert result.confidence > 0.0
        assert result.confidence == SUPERSEDED_CONFIDENCE

    def test_clamp_enforced(self):
        """_clamp enforces bounds."""
        assert _clamp(-0.5) == 0.0
        assert _clamp(1.5) == 1.0
        assert _clamp(0.5) == 0.5


# ═════════════════════════════════════════════════════════════
# SECTION B — DECAY
# ═════════════════════════════════════════════════════════════


class TestDecay:
    """Time-based decay: linear, bounded, deterministic."""

    def test_fresh_record_no_decay(self):
        """Record executed now → no decay."""
        result = ConfidenceEngine.apply_decay(0.9, _T0, _T0)
        assert result.confidence == 0.9

    def test_future_timestamp_no_decay(self):
        """now < executed_at → no decay (edge case)."""
        result = ConfidenceEngine.apply_decay(
            0.9, _T0, _T0 - timedelta(hours=1),
        )
        assert result.confidence == 0.9
        assert result.basis == "no_decay_future_timestamp"

    def test_1_day_decay(self):
        """1 day → small decay."""
        result = ConfidenceEngine.apply_decay(0.9, _T0, _T1_DAY)
        expected = 0.9 - (1 * DAILY_DECAY_RATE)
        assert result.confidence == pytest.approx(expected, abs=1e-9)

    def test_30_day_decay(self):
        """30 days → modest decay."""
        result = ConfidenceEngine.apply_decay(0.9, _T0, _T30_DAYS)
        expected = 0.9 - (30 * DAILY_DECAY_RATE)
        assert result.confidence == pytest.approx(expected, abs=1e-9)

    def test_180_day_decay(self):
        """180 days → meaningful decay, but still above floor."""
        result = ConfidenceEngine.apply_decay(0.9, _T0, _T180_DAYS)
        expected = max(DECAY_FLOOR, 0.9 - (180 * DAILY_DECAY_RATE))
        assert result.confidence == pytest.approx(expected, abs=1e-9)
        assert result.confidence >= DECAY_FLOOR

    def test_365_day_decay_hits_floor(self):
        """1 year → floor reached for most starting values."""
        result = ConfidenceEngine.apply_decay(0.5, _T0, _T365_DAYS)
        assert result.confidence == DECAY_FLOOR

    def test_new_record_higher_than_old(self):
        """Same base confidence: newer record > older record."""
        new_result = ConfidenceEngine.apply_decay(0.9, _T0, _T1_DAY)
        old_result = ConfidenceEngine.apply_decay(0.9, _T0, _T30_DAYS)
        assert new_result.confidence > old_result.confidence

    def test_deterministic_repeated_runs(self):
        """Same input → same output, every time."""
        results = [
            ConfidenceEngine.apply_decay(0.85, _T0, _T90_DAYS)
            for _ in range(100)
        ]
        assert all(
            r.confidence == results[0].confidence for r in results
        )


# ═════════════════════════════════════════════════════════════
# SECTION C — CONTRADICTIONS
# ═════════════════════════════════════════════════════════════


class TestContradictions:
    """Contradiction penalty stacking."""

    def test_zero_contradictions_no_penalty(self):
        """No contradictions → no change."""
        result = ConfidenceEngine.apply_contradiction_penalty(0.9, 0)
        assert result.confidence == 0.9
        assert result.basis == "no_contradictions"

    def test_one_contradiction_reduces(self):
        """One contradiction → significant drop."""
        result = ConfidenceEngine.apply_contradiction_penalty(0.9, 1)
        expected = 0.9 - CONTRADICTION_PENALTY
        assert result.confidence == pytest.approx(expected, abs=1e-9)

    def test_two_contradictions_reduce_more(self):
        """Two contradictions → larger drop."""
        r1 = ConfidenceEngine.apply_contradiction_penalty(0.9, 1)
        r2 = ConfidenceEngine.apply_contradiction_penalty(0.9, 2)
        assert r2.confidence < r1.confidence

    def test_contradiction_stacks_correctly(self):
        """Penalty = count * CONTRADICTION_PENALTY."""
        result = ConfidenceEngine.apply_contradiction_penalty(0.9, 3)
        expected = max(0.0, 0.9 - (3 * CONTRADICTION_PENALTY))
        assert result.confidence == pytest.approx(expected, abs=1e-9)

    def test_contradiction_clamps_to_zero(self):
        """Extreme contradictions → 0.0, never negative."""
        result = ConfidenceEngine.apply_contradiction_penalty(0.3, 5)
        assert result.confidence == 0.0

    def test_contradiction_plus_decay_combine(self):
        """Both factors reduce confidence, neither dominates incorrectly."""
        decayed = ConfidenceEngine.apply_decay(0.9, _T0, _T30_DAYS)
        contradicted = ConfidenceEngine.apply_contradiction_penalty(
            decayed.confidence, 1,
        )
        # Both applied: lower than either alone
        assert contradicted.confidence < decayed.confidence
        assert contradicted.confidence < 0.9 - CONTRADICTION_PENALTY

    def test_superseded_dominates_contradiction(self):
        """Superseded collapse overrides contradiction penalty."""
        # Recompute with both superseded and contradictions
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T1_DAY,
            contradiction_count=3,
            is_superseded=True,
        )
        assert result.confidence == SUPERSEDED_CONFIDENCE


# ═════════════════════════════════════════════════════════════
# SECTION D — RECOVERY
# ═════════════════════════════════════════════════════════════


class TestRecovery:
    """Execution-backed recovery only. Capped."""

    def test_matching_execution_recovers(self):
        """Same intent, same success, same outcome → recovery."""
        result = ConfidenceEngine.apply_recovery(
            0.7, "success", {"files": 42}, "success", {"files": 42},
        )
        expected = 0.7 + RECOVERY_PER_CONFIRMATION
        assert result.confidence == pytest.approx(expected, abs=1e-9)
        assert result.basis == "execution_backed_recovery"

    def test_failed_execution_no_recovery(self):
        """Failed confirming execution → no recovery."""
        result = ConfidenceEngine.apply_recovery(
            0.5, "failed", {}, "success", {"files": 42},
        )
        assert result.confidence == 0.5
        assert "denied" in result.basis

    def test_existing_failure_no_recovery(self):
        """Existing record is failure → no recovery."""
        result = ConfidenceEngine.apply_recovery(
            0.5, "success", {"files": 42}, "failed", {},
        )
        assert result.confidence == 0.5

    def test_different_outcome_no_recovery(self):
        """Same intent but different outcomes → no recovery."""
        result = ConfidenceEngine.apply_recovery(
            0.7, "success", {"files": 42}, "success", {"files": 0},
        )
        assert result.confidence == 0.7
        assert "mismatch" in result.basis

    def test_recovery_capped_at_ceiling(self):
        """Recovery cannot exceed RECOVERY_CEILING (0.95)."""
        result = ConfidenceEngine.apply_recovery(
            0.93, "success", {"a": 1}, "success", {"a": 1},
        )
        assert result.confidence <= RECOVERY_CEILING
        assert result.confidence == RECOVERY_CEILING  # 0.93 + 0.05 → 0.95

    def test_recovery_never_reaches_1_0(self):
        """No amount of recovery can reach 1.0."""
        conf = 0.5
        for _ in range(100):
            result = ConfidenceEngine.apply_recovery(
                conf, "success", {"a": 1}, "success", {"a": 1},
            )
            conf = result.confidence

        assert conf <= RECOVERY_CEILING
        assert conf < 1.0

    def test_retrieval_does_not_change_confidence(self):
        """Confidence has no 'retrieval' or 'read' method.

        This is an architectural assertion: the ConfidenceEngine
        has NO method that increases confidence based on reads.
        """
        engine_methods = dir(ConfidenceEngine)
        forbidden = [
            "on_retrieval", "on_read", "on_access",
            "boost_from_ranking", "boost_from_similarity",
        ]
        for method in forbidden:
            assert method not in engine_methods, (
                f"FORBIDDEN method '{method}' found on ConfidenceEngine"
            )


# ═════════════════════════════════════════════════════════════
# SECTION E — SAFETY / DETERMINISM
# ═════════════════════════════════════════════════════════════


class TestSafety:
    """Deterministic, no hidden mutation, explainable."""

    def test_same_input_same_output(self):
        """Determinism: identical inputs → identical results."""
        for _ in range(50):
            result = ConfidenceEngine.recompute(
                final_status="success",
                trace_source="state_manager_full",
                executed_at=_T0,
                now=_T30_DAYS,
                contradiction_count=1,
                is_superseded=False,
            )
            assert result.confidence == pytest.approx(
                ConfidenceEngine.recompute(
                    final_status="success",
                    trace_source="state_manager_full",
                    executed_at=_T0,
                    now=_T30_DAYS,
                    contradiction_count=1,
                    is_superseded=False,
                ).confidence,
                abs=1e-12,
            )

    def test_no_hidden_mutation(self):
        """Functions are pure — no internal state modified."""
        r1 = ConfidenceEngine.apply_decay(0.9, _T0, _T30_DAYS)
        r2 = ConfidenceEngine.apply_decay(0.9, _T0, _T30_DAYS)
        assert r1.confidence == r2.confidence
        assert r1.components == r2.components

    def test_result_is_frozen(self):
        """ConfidenceResult is immutable (frozen dataclass)."""
        result = ConfidenceEngine.initial_score("success", "state_manager_full")
        with pytest.raises(AttributeError):
            result.confidence = 0.0  # type: ignore

    def test_result_has_basis(self):
        """Every result has a non-empty basis string."""
        for status in INITIAL_SCORES:
            result = ConfidenceEngine.initial_score(
                status, "state_manager_full",
            )
            assert result.basis
            assert isinstance(result.basis, str)

    def test_result_has_components(self):
        """Every result has a components dict for explainability."""
        result = ConfidenceEngine.recompute(
            final_status="failed",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T30_DAYS,
            contradiction_count=2,
            is_superseded=False,
        )
        assert "initial" in result.components
        assert "after_decay" in result.components
        assert "after_contradiction" in result.components


# ═════════════════════════════════════════════════════════════
# SECTION F — SUPERSEDED
# ═════════════════════════════════════════════════════════════


class TestSuperseded:
    """Superseded collapse: aggressive, non-negotiable."""

    def test_superseded_collapses_to_target(self):
        """Superseded → SUPERSEDED_CONFIDENCE."""
        result = ConfidenceEngine.collapse_superseded(1.0, True)
        assert result.confidence == SUPERSEDED_CONFIDENCE

    def test_not_superseded_unchanged(self):
        """Not superseded → confidence unchanged."""
        result = ConfidenceEngine.collapse_superseded(0.8, False)
        assert result.confidence == 0.8

    def test_superseded_overrides_high_initial(self):
        """Even full-trace success → near-zero when superseded."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T0,
            contradiction_count=0,
            is_superseded=True,
        )
        assert result.confidence == SUPERSEDED_CONFIDENCE

    def test_superseded_overrides_contradiction(self):
        """Superseded dominates contradiction penalty."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T0,
            contradiction_count=5,
            is_superseded=True,
        )
        assert result.confidence == SUPERSEDED_CONFIDENCE


# ═════════════════════════════════════════════════════════════
# SECTION G — INITIAL SCORE
# ═════════════════════════════════════════════════════════════


class TestInitialScore:
    """Initial score ordering and trace adjustments."""

    def test_success_highest(self):
        """SUCCESS has highest initial score."""
        s = ConfidenceEngine.initial_score("success", "state_manager_full")
        f = ConfidenceEngine.initial_score("failed", "state_manager_full")
        b = ConfidenceEngine.initial_score("blocked", "state_manager_full")
        assert s.confidence >= f.confidence
        assert f.confidence >= b.confidence

    def test_ordering_invariant(self):
        """SUCCESS > FAILED/TIMEOUT > BLOCKED/SKIPPED."""
        scores = {
            status: ConfidenceEngine.initial_score(
                status, "state_manager_full",
            ).confidence
            for status in INITIAL_SCORES
        }
        assert scores["success"] >= scores["failed"]
        assert scores["failed"] >= scores["blocked"]
        assert scores["blocked"] == scores["skipped"]
        assert scores["failed"] == scores["timeout"]

    def test_full_trace_bonus(self):
        """Full trace gives higher score than synthetic."""
        full = ConfidenceEngine.initial_score(
            "success", "state_manager_full",
        )
        synthetic = ConfidenceEngine.initial_score(
            "success", "single_step_synthetic",
        )
        assert full.confidence > synthetic.confidence

    def test_success_full_trace_is_1_0(self):
        """success + full trace = 1.0 (maximum initial)."""
        result = ConfidenceEngine.initial_score(
            "success", "state_manager_full",
        )
        assert result.confidence == 1.0

    def test_success_synthetic_is_0_9(self):
        """success + synthetic trace = 0.9."""
        result = ConfidenceEngine.initial_score(
            "success", "single_step_synthetic",
        )
        assert result.confidence == 0.9

    def test_success_in_failed_plan_capped(self):
        """Success in a failed plan → FAILED_PLAN_CAP."""
        result = ConfidenceEngine.initial_score(
            "success", "state_manager_full", plan_status="failed",
        )
        assert result.confidence == FAILED_PLAN_CAP
        assert result.basis == "success_in_failed_plan"


# ═════════════════════════════════════════════════════════════
# SECTION H — FULL RECOMPUTE
# ═════════════════════════════════════════════════════════════


class TestRecompute:
    """End-to-end recompute pipeline."""

    def test_fresh_success_full_trace(self):
        """Fresh success with full trace → 1.0."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T0,
            contradiction_count=0,
            is_superseded=False,
        )
        assert result.confidence == 1.0

    def test_30_day_old_success(self):
        """30-day old success → initial - decay."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T30_DAYS,
            contradiction_count=0,
            is_superseded=False,
        )
        expected = 1.0 - (30 * DAILY_DECAY_RATE)
        assert result.confidence == pytest.approx(expected, abs=1e-9)

    def test_contradicted_and_decayed(self):
        """Both decay and contradiction applied correctly."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T30_DAYS,
            contradiction_count=1,
            is_superseded=False,
        )
        after_decay = 1.0 - (30 * DAILY_DECAY_RATE)
        after_contradiction = after_decay - CONTRADICTION_PENALTY
        assert result.confidence == pytest.approx(
            max(0.0, after_contradiction), abs=1e-9,
        )

    def test_superseded_ignores_all_else(self):
        """Superseded → SUPERSEDED_CONFIDENCE regardless of other factors."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T0,
            contradiction_count=0,
            is_superseded=True,
        )
        assert result.confidence == SUPERSEDED_CONFIDENCE

    def test_recompute_basis_is_explainable(self):
        """Basis string contains all contributing factors."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T30_DAYS,
            contradiction_count=2,
            is_superseded=False,
        )
        assert "full_trace" in result.basis
        assert "decay" in result.basis
        assert "contradictions" in result.basis

    def test_recompute_components_complete(self):
        """Components dict has all expected keys."""
        result = ConfidenceEngine.recompute(
            final_status="failed",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T90_DAYS,
            contradiction_count=1,
            is_superseded=False,
        )
        expected_keys = {
            "initial", "initial_basis", "after_decay",
            "days_elapsed", "after_contradiction",
            "contradiction_count", "final",
        }
        assert expected_keys.issubset(set(result.components.keys()))

    def test_failed_plan_recompute(self):
        """Success in failed plan + decay + contradiction."""
        result = ConfidenceEngine.recompute(
            final_status="success",
            trace_source="state_manager_full",
            executed_at=_T0,
            now=_T30_DAYS,
            contradiction_count=1,
            is_superseded=False,
            plan_status="failed",
        )
        # Plan cap → 0.60, then decay, then contradiction
        after_decay = max(DECAY_FLOOR, 0.60 - (30 * DAILY_DECAY_RATE))
        after_contra = max(0.0, after_decay - CONTRADICTION_PENALTY)
        assert result.confidence == pytest.approx(after_contra, abs=1e-9)
