"""Phase 6 Tests: Learning Gate"""
import pytest
from learning.learning_gate import LearningGate
from learning.learning_models import (
    LearningRecommendation,
    RecommendationType,
    StrategyRecommendation,
)


def _valid_rec(rtype=RecommendationType.ESCALATE_EARLIER, intent="test"):
    return StrategyRecommendation(
        recommendation_type=rtype,
        target_intent=intent,
        rationale="Valid rationale for recommendation.",
        evidence_basis="5 failures observed.",
        constitutional_basis="AUTONOMY_DOCTRINE §5.",
        confidence_in_recommendation=0.80,
        refusal_conditions=("Do not apply if resolved",),
    )


def _bad_rec(**overrides):
    defaults = {
        "recommendation_type": RecommendationType.ESCALATE_EARLIER,
        "target_intent": "test",
        "rationale": "Valid rationale.",
        "evidence_basis": "Evidence.",
        "constitutional_basis": "DOCTRINE §5.",
        "confidence_in_recommendation": 0.80,
        "refusal_conditions": ("condition",),
    }
    defaults.update(overrides)
    return StrategyRecommendation(**defaults)


def _learning(recs):
    return LearningRecommendation(
        recommendations=tuple(recs),
        patterns_detected=len(recs),
        drift_alerts=0,
        constitutional_valid=True,
        gate_rationale="Pending.",
    )


class TestRejectsConstitutionalViolations:
    def test_rejects_no_rationale(self):
        rec = _bad_rec(rationale="")
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved
        assert any("LAW-06" in v for v in r.violations)

    def test_rejects_no_evidence_basis(self):
        rec = _bad_rec(evidence_basis="")
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved

    def test_rejects_no_constitutional_basis(self):
        rec = _bad_rec(constitutional_basis="")
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved

    def test_rejects_no_refusal_conditions(self):
        rec = _bad_rec(refusal_conditions=())
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved

    def test_rejects_permission_bypass_language(self):
        rec = _bad_rec(rationale="bypass permission checks for speed")
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved
        assert any("LAW-03" in v for v in r.violations)


class TestBlocksWriteMutation:
    def test_no_write_methods_on_gate(self):
        forbidden = {"write", "insert", "update", "delete", "store", "execute"}
        methods = [m for m in dir(LearningGate) if not m.startswith("_")]
        for method in methods:
            assert not any(f in method.lower() for f in forbidden)


class TestBlocksConfidenceMutation:
    def test_confidence_penalty_allowed_as_recommendation(self):
        rec = _valid_rec(RecommendationType.APPLY_CONFIDENCE_PENALTY)
        r = LearningGate.validate(_learning([rec]))
        assert r.approved

    def test_direct_modification_language_rejected(self):
        rec = _bad_rec(
            recommendation_type=RecommendationType.APPLY_CONFIDENCE_PENALTY,
            rationale="directly modify confidence values in store",
        )
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved


class TestBlocksReflectionAuthorityLeak:
    def test_valid_recommendation_approved(self):
        rec = _valid_rec()
        r = LearningGate.validate(_learning([rec]))
        assert r.approved

    def test_empty_recommendations_approved(self):
        r = LearningGate.validate(_learning([]))
        assert r.approved


class TestGateProperties:
    def test_result_is_frozen(self):
        r = LearningGate.validate(_learning([_valid_rec()]))
        with pytest.raises(AttributeError):
            r.approved = False

    def test_result_has_rationale(self):
        r = LearningGate.validate(_learning([_valid_rec()]))
        assert r.rationale
        assert len(r.rationale) > 10

    def test_rejection_lists_violations(self):
        rec = _bad_rec(rationale="", evidence_basis="")
        r = LearningGate.validate(_learning([rec]))
        assert not r.approved
        assert len(r.violations) >= 2

    def test_deterministic(self):
        rec = _valid_rec()
        r1 = LearningGate.validate(_learning([rec]))
        r2 = LearningGate.validate(_learning([rec]))
        assert r1.approved == r2.approved
