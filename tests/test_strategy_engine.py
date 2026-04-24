"""Phase 6 Tests: Strategy Engine"""
import pytest
from learning.learning_models import (
    DetectedPattern, PatternType, RecommendationType,
)
from learning.strategy_engine import StrategyEngine


def _pattern(ptype, intent="test", count=5, conf=0.80, evidence=None):
    return DetectedPattern(
        pattern_type=ptype, intent=intent,
        description=f"Test pattern for {ptype.value}",
        occurrence_count=count, confidence_in_pattern=conf,
        evidence=evidence or {"rate": 0.60},
    )


class TestRecommendationGeneration:
    def test_repeated_failure_generates_escalate(self):
        r = StrategyEngine.evaluate((_pattern(PatternType.REPEATED_FAILURE),))
        assert any(r.recommendation_type == RecommendationType.ESCALATE_EARLIER for r in r)

    def test_retry_loop_generates_reduce_budget(self):
        r = StrategyEngine.evaluate((_pattern(PatternType.RETRY_LOOP),))
        assert any(r.recommendation_type == RecommendationType.REDUCE_RETRY_BUDGET for r in r)

    def test_synthetic_generates_penalty(self):
        r = StrategyEngine.evaluate((_pattern(PatternType.SYNTHETIC_OVERESTIMATE, evidence={"delta": 0.15}),))
        assert any(r.recommendation_type == RecommendationType.APPLY_CONFIDENCE_PENALTY for r in r)

    def test_stale_generates_flag(self):
        r = StrategyEngine.evaluate((_pattern(PatternType.STALE_DEPENDENCY),))
        assert any(r.recommendation_type == RecommendationType.FLAG_STALE_EVIDENCE for r in r)

    def test_contradiction_generates_surface(self):
        r = StrategyEngine.evaluate((_pattern(PatternType.CONTRADICTION_TREND, evidence={"rate": 0.20}),))
        assert any(r.recommendation_type == RecommendationType.SURFACE_CONTRADICTION for r in r)

    def test_empty_patterns_empty_result(self):
        r = StrategyEngine.evaluate(())
        assert len(r) == 0


class TestNoAuthorityLeakage:
    def test_recommendations_have_rationale(self):
        recs = StrategyEngine.evaluate((_pattern(PatternType.REPEATED_FAILURE),))
        for r in recs:
            assert r.rationale
            assert len(r.rationale) > 10

    def test_recommendations_have_constitutional_basis(self):
        recs = StrategyEngine.evaluate((_pattern(PatternType.RETRY_LOOP),))
        for r in recs:
            assert r.constitutional_basis
            assert "DOCTRINE" in r.constitutional_basis or "CONSTITUTION" in r.constitutional_basis

    def test_recommendations_have_refusal_conditions(self):
        recs = StrategyEngine.evaluate((_pattern(PatternType.REPEATED_FAILURE),))
        for r in recs:
            assert r.refusal_conditions
            assert len(r.refusal_conditions) > 0

    def test_no_planner_override(self):
        """Strategy engine has no execute/authorize methods."""
        forbidden = {"execute", "authorize", "override", "bypass", "grant"}
        methods = [m for m in dir(StrategyEngine) if not m.startswith("_")]
        for method in methods:
            assert not any(f in method.lower() for f in forbidden)

    def test_recommendations_are_frozen(self):
        recs = StrategyEngine.evaluate((_pattern(PatternType.REPEATED_FAILURE),))
        with pytest.raises(AttributeError):
            recs[0].rationale = "hacked"

    def test_deterministic_output(self):
        p = (_pattern(PatternType.REPEATED_FAILURE),)
        r1 = StrategyEngine.evaluate(p)
        r2 = StrategyEngine.evaluate(p)
        assert len(r1) == len(r2)
        for a, b in zip(r1, r2):
            assert a.recommendation_type == b.recommendation_type
