"""Phase 6 Tests: Recommendation Engine"""
import pytest
from learning.recommendation_engine import RecommendationEngine
from learning.learning_models import RecommendationType


def _rec(intent="test", status="success", confidence=0.9, retries=0,
         trace_source="state_manager_full", memory_age_days=1.0,
         contradiction_markers=None, failure_reason=None):
    return {
        "intent": intent, "final_status": status, "confidence": confidence,
        "retries": retries, "trace_source": trace_source,
        "memory_age_days": memory_age_days,
        "contradiction_markers": contradiction_markers or [],
        "failure_reason": failure_reason,
    }


class TestFullPipeline:
    def test_generates_from_failures(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        records += [_rec("deploy", "success")]
        r = RecommendationEngine.generate(records)
        assert r.patterns_detected > 0
        assert len(r.recommendations) > 0

    def test_empty_records_no_crash(self):
        r = RecommendationEngine.generate([])
        assert r.patterns_detected == 0
        assert len(r.recommendations) == 0

    def test_healthy_records_few_recommendations(self):
        records = [_rec("deploy", "success") for _ in range(10)]
        r = RecommendationEngine.generate(records)
        assert r.patterns_detected == 0

    def test_drift_adds_recommendations(self):
        records = [_rec(confidence=0.95) for _ in range(10)]
        r = RecommendationEngine.generate(records)
        assert r.drift_alerts > 0
        assert any(
            rec.recommendation_type == RecommendationType.INCREASE_MONITORING
            for rec in r.recommendations
        )

    def test_contradiction_drift_surfaces(self):
        records = [_rec(contradiction_markers=["x"]) for _ in range(5)]
        records += [_rec() for _ in range(5)]
        r = RecommendationEngine.generate(records)
        assert any(
            rec.recommendation_type == RecommendationType.SURFACE_CONTRADICTION
            for rec in r.recommendations
        )


class TestRecommendationQuality:
    def test_all_have_rationale(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        r = RecommendationEngine.generate(records)
        for rec in r.recommendations:
            assert rec.rationale
            assert len(rec.rationale) > 10

    def test_all_have_evidence_basis(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        r = RecommendationEngine.generate(records)
        for rec in r.recommendations:
            assert rec.evidence_basis

    def test_all_have_constitutional_basis(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        r = RecommendationEngine.generate(records)
        for rec in r.recommendations:
            assert rec.constitutional_basis

    def test_all_have_refusal_conditions(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        r = RecommendationEngine.generate(records)
        for rec in r.recommendations:
            assert rec.refusal_conditions


class TestRecommendationProperties:
    def test_result_is_frozen(self):
        r = RecommendationEngine.generate([_rec()])
        with pytest.raises(AttributeError):
            r.patterns_detected = 999

    def test_deterministic(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        r1 = RecommendationEngine.generate(records)
        r2 = RecommendationEngine.generate(records)
        assert r1.patterns_detected == r2.patterns_detected
        assert len(r1.recommendations) == len(r2.recommendations)
