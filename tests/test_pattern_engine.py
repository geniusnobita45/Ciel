"""Phase 6 Tests: Pattern Engine"""
import pytest
from learning.pattern_engine import PatternEngine, MIN_PATTERN_OCCURRENCES
from learning.learning_models import PatternType


def _make_record(intent="test", status="success", confidence=0.9, retries=0,
                 trace_source="state_manager_full", memory_age_days=1.0,
                 contradiction_markers=None, failure_reason=None):
    return {
        "intent": intent, "final_status": status, "confidence": confidence,
        "retries": retries, "trace_source": trace_source,
        "memory_age_days": memory_age_days,
        "contradiction_markers": contradiction_markers or [],
        "failure_reason": failure_reason,
    }


class TestRepeatedFailureDetection:
    def test_detects_high_failure_rate(self):
        records = [_make_record("deploy", "failed") for _ in range(5)]
        records += [_make_record("deploy", "success")]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.REPEATED_FAILURE in types

    def test_ignores_low_failure_rate(self):
        records = [_make_record("deploy", "success") for _ in range(8)]
        records += [_make_record("deploy", "failed")]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.REPEATED_FAILURE not in types

    def test_ignores_insufficient_data(self):
        records = [_make_record("deploy", "failed"), _make_record("deploy", "failed")]
        r = PatternEngine.analyze(records)
        assert len(r.patterns) == 0

    def test_per_intent_isolation(self):
        records = [_make_record("a", "failed") for _ in range(5)]
        records += [_make_record("b", "success") for _ in range(5)]
        r = PatternEngine.analyze(records)
        intents = [p.intent for p in r.patterns if p.pattern_type == PatternType.REPEATED_FAILURE]
        assert "a" in intents
        assert "b" not in intents


class TestRetryLoopDetection:
    def test_detects_retry_loop(self):
        records = [_make_record("deploy", "failed", retries=3) for _ in range(4)]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.RETRY_LOOP in types

    def test_no_loop_with_low_retries(self):
        records = [_make_record("deploy", "failed", retries=0) for _ in range(4)]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.RETRY_LOOP not in types


class TestSyntheticOverestimate:
    def test_detects_synthetic_overestimate(self):
        synthetic = [_make_record(trace_source="single_step_synthetic", status="success") for _ in range(5)]
        real = [_make_record(trace_source="state_manager_full", status="failed") for _ in range(5)]
        r = PatternEngine.analyze(synthetic + real)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.SYNTHETIC_OVERESTIMATE in types

    def test_no_overestimate_when_equal(self):
        synthetic = [_make_record(trace_source="single_step_synthetic", status="success") for _ in range(5)]
        real = [_make_record(trace_source="state_manager_full", status="success") for _ in range(5)]
        r = PatternEngine.analyze(synthetic + real)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.SYNTHETIC_OVERESTIMATE not in types


class TestStaleDependency:
    def test_detects_stale_records(self):
        records = [_make_record("deploy", memory_age_days=14.0) for _ in range(4)]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.STALE_DEPENDENCY in types

    def test_fresh_records_no_alert(self):
        records = [_make_record("deploy", memory_age_days=1.0) for _ in range(4)]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.STALE_DEPENDENCY not in types


class TestContradictionTrend:
    def test_detects_high_contradiction_rate(self):
        records = [_make_record(contradiction_markers=["x"]) for _ in range(4)]
        records += [_make_record() for _ in range(3)]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.CONTRADICTION_TREND in types

    def test_low_contradiction_no_alert(self):
        records = [_make_record(contradiction_markers=["x"])]
        records += [_make_record() for _ in range(20)]
        r = PatternEngine.analyze(records)
        types = [p.pattern_type for p in r.patterns]
        assert PatternType.CONTRADICTION_TREND not in types


class TestPatternProperties:
    def test_empty_records_no_crash(self):
        r = PatternEngine.analyze([])
        assert r.total_records_analyzed == 0
        assert len(r.patterns) == 0

    def test_report_is_frozen(self):
        r = PatternEngine.analyze([_make_record()])
        with pytest.raises(AttributeError):
            r.total_records_analyzed = 999

    def test_deterministic_output(self):
        records = [_make_record("deploy", "failed") for _ in range(5)]
        r1 = PatternEngine.analyze(records)
        r2 = PatternEngine.analyze(records)
        assert r1.patterns == r2.patterns

    def test_no_write_path(self):
        """Pattern engine has no write/insert/update/delete methods."""
        forbidden = {"write", "insert", "update", "delete", "store", "save"}
        methods = [m for m in dir(PatternEngine) if not m.startswith("_")]
        for method in methods:
            assert not any(f in method.lower() for f in forbidden), (
                f"PatternEngine has forbidden method: {method}"
            )
