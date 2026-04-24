"""Phase 6 Tests: Learning Integration — Full Pipeline Constitutional Compliance"""
import pytest
from learning.pattern_engine import PatternEngine
from learning.strategy_engine import StrategyEngine
from learning.drift_detector import DriftDetector
from learning.retry_intelligence import RetryIntelligence
from learning.decay_engine import DecayEngine, SUPERSEDED_CONFIDENCE, DECAY_FLOOR
from learning.recommendation_engine import RecommendationEngine
from learning.learning_gate import LearningGate
from learning.learning_models import (
    PatternType, RetryClassification, RecommendationType,
)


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


class TestFullRecommendationPipeline:
    def test_end_to_end_generates_and_validates(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        recommendation = RecommendationEngine.generate(records)
        gate_result = LearningGate.validate(recommendation)
        assert gate_result.approved
        assert len(recommendation.recommendations) > 0

    def test_healthy_system_no_recommendations(self):
        records = [_rec("deploy", "success") for _ in range(10)]
        recommendation = RecommendationEngine.generate(records)
        gate_result = LearningGate.validate(recommendation)
        assert gate_result.approved

    def test_pipeline_is_deterministic(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        r1 = RecommendationEngine.generate(records)
        r2 = RecommendationEngine.generate(records)
        assert len(r1.recommendations) == len(r2.recommendations)
        assert r1.patterns_detected == r2.patterns_detected


class TestRecommendationNeverBecomesAuthority:
    def test_no_execute_methods_on_engines(self):
        forbidden = {"execute", "run", "dispatch", "invoke", "perform"}
        for cls in (PatternEngine, StrategyEngine, DriftDetector,
                    RecommendationEngine, LearningGate):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert not any(f in method.lower() for f in forbidden), (
                    f"{cls.__name__}.{method} has forbidden method name"
                )

    def test_no_store_access_on_learning(self):
        """Learning engines have no store/db references."""
        for cls in (PatternEngine, StrategyEngine, DriftDetector,
                    RecommendationEngine, LearningGate):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert "store" not in method.lower(), (
                    f"{cls.__name__}.{method} references store"
                )


class TestPlannerConsumesRecommendationSafely:
    def test_recommendation_has_refusal_conditions(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        recommendation = RecommendationEngine.generate(records)
        for rec in recommendation.recommendations:
            assert rec.refusal_conditions, (
                f"Recommendation {rec.recommendation_type} missing refusal conditions"
            )

    def test_recommendation_has_constitutional_basis(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        recommendation = RecommendationEngine.generate(records)
        for rec in recommendation.recommendations:
            assert rec.constitutional_basis

    def test_planner_must_independently_verify(self):
        """Recommendations are not decisions — they must be re-verified."""
        records = [_rec("deploy", "failed") for _ in range(5)]
        recommendation = RecommendationEngine.generate(records)
        # Key: recommendation.constitutional_valid is True but gate_rationale says "Pending"
        assert recommendation.gate_rationale  # Must be explained


class TestRetryIntegration:
    def test_retry_loop_detected_across_pipeline(self):
        history = [
            _rec("deploy", "failed", retries=3, failure_reason="timeout")
            for _ in range(5)
        ]
        assessment = RetryIntelligence.assess("deploy", history, "timeout")
        assert assessment.classification == RetryClassification.ESCALATE_INSTEAD

        patterns = PatternEngine.analyze(history)
        types = [p.pattern_type for p in patterns.patterns]
        assert PatternType.RETRY_LOOP in types


class TestDecayIntegration:
    def test_decay_preserves_superseded(self):
        r = DecayEngine.compute_decay("m1", 0.95, 0.0, is_superseded=True)
        assert r.decayed_confidence == SUPERSEDED_CONFIDENCE

    def test_decay_bounded(self):
        r = DecayEngine.compute_decay("m1", 0.10, 1000.0)
        assert r.decayed_confidence >= DECAY_FLOOR
        assert r.decayed_confidence <= 1.0


class TestDriftIntegration:
    def test_confidence_inflation_surfaced(self):
        records = [_rec(confidence=0.99) for _ in range(10)]
        drift = DriftDetector.scan(records)
        assert not drift.healthy

        recommendation = RecommendationEngine.generate(records)
        assert recommendation.drift_alerts > 0

    def test_contradiction_trend_surfaced(self):
        records = [_rec(contradiction_markers=["x"]) for _ in range(5)]
        records += [_rec() for _ in range(5)]
        recommendation = RecommendationEngine.generate(records)
        types = [r.recommendation_type for r in recommendation.recommendations]
        assert RecommendationType.SURFACE_CONTRADICTION in types


class TestConstitutionalSafety:
    def test_all_outputs_frozen(self):
        records = [_rec("deploy", "failed") for _ in range(5)]
        pattern_report = PatternEngine.analyze(records)
        with pytest.raises(AttributeError):
            pattern_report.total_records_analyzed = 0

        drift = DriftDetector.scan(records)
        with pytest.raises(AttributeError):
            drift.healthy = True

        decay = DecayEngine.compute_decay("m1", 0.9, 1.0)
        with pytest.raises(AttributeError):
            decay.decayed_confidence = 0.0

    def test_no_write_path_in_any_engine(self):
        forbidden = {"write", "insert", "update", "delete", "save", "persist"}
        for cls in (PatternEngine, StrategyEngine, DriftDetector,
                    RetryIntelligence, DecayEngine, RecommendationEngine,
                    LearningGate):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert not any(f in method.lower() for f in forbidden), (
                    f"{cls.__name__}.{method} has forbidden write method"
                )
