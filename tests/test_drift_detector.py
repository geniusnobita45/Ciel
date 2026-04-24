"""Phase 6 Tests: Drift Detector"""
import pytest
from learning.drift_detector import (
    DriftDetector, CONTRADICTION_RATE_THRESHOLD,
    CONFIDENCE_INFLATION_THRESHOLD,
)
from learning.learning_models import DriftType


def _rec(confidence=0.5, contradiction=False, stale=False, status="success"):
    return {
        "confidence": confidence,
        "contradiction_markers": ["x"] if contradiction else [],
        "memory_age_days": 14.0 if stale else 1.0,
        "final_status": status,
    }


class TestContradictionDrift:
    def test_high_contradiction_rate_alerts(self):
        records = [_rec(contradiction=True) for _ in range(5)]
        records += [_rec() for _ in range(5)]
        r = DriftDetector.scan(records)
        assert not r.healthy
        types = [a.drift_type for a in r.alerts]
        assert DriftType.CONTRADICTION_FREQUENCY in types

    def test_low_contradiction_no_alert(self):
        records = [_rec(contradiction=True)]
        records += [_rec() for _ in range(20)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.CONTRADICTION_FREQUENCY not in types


class TestConfidenceInflation:
    def test_high_confidence_cluster_alerts(self):
        records = [_rec(confidence=0.95) for _ in range(10)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.CONFIDENCE_INFLATION in types

    def test_normal_confidence_no_alert(self):
        records = [_rec(confidence=0.5) for _ in range(10)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.CONFIDENCE_INFLATION not in types


class TestStaleMemoryGrowth:
    def test_high_stale_rate_alerts(self):
        records = [_rec(stale=True) for _ in range(5)]
        records += [_rec() for _ in range(3)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.STALE_MEMORY_GROWTH in types

    def test_fresh_records_no_alert(self):
        records = [_rec(stale=False) for _ in range(10)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.STALE_MEMORY_GROWTH not in types


class TestRefusalRate:
    def test_high_refusal_rate_alerts(self):
        records = [_rec(status="blocked") for _ in range(6)]
        records += [_rec() for _ in range(4)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.REFUSAL_RATE_INCREASE in types

    def test_low_refusal_no_alert(self):
        records = [_rec(status="blocked")]
        records += [_rec() for _ in range(10)]
        r = DriftDetector.scan(records)
        types = [a.drift_type for a in r.alerts]
        assert DriftType.REFUSAL_RATE_INCREASE not in types


class TestDriftProperties:
    def test_empty_records_healthy(self):
        r = DriftDetector.scan([])
        assert r.healthy

    def test_all_clear_healthy(self):
        records = [_rec() for _ in range(10)]
        r = DriftDetector.scan(records)
        assert r.healthy

    def test_report_is_frozen(self):
        r = DriftDetector.scan([_rec()])
        with pytest.raises(AttributeError):
            r.healthy = False

    def test_deterministic(self):
        records = [_rec(confidence=0.95) for _ in range(10)]
        r1 = DriftDetector.scan(records)
        r2 = DriftDetector.scan(records)
        assert r1.healthy == r2.healthy
        assert len(r1.alerts) == len(r2.alerts)

    def test_alert_has_threshold(self):
        records = [_rec(contradiction=True) for _ in range(5)]
        records += [_rec() for _ in range(5)]
        r = DriftDetector.scan(records)
        for alert in r.alerts:
            assert alert.threshold > 0
            assert alert.metric_value > 0
