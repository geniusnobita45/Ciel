"""Phase 6 Tests: Decay Engine"""
import pytest
from learning.decay_engine import (
    DecayEngine, DAILY_DECAY_RATE, DECAY_FLOOR, SUPERSEDED_CONFIDENCE,
)


class TestStaleDecay:
    def test_fresh_record_minimal_decay(self):
        r = DecayEngine.compute_decay("m1", 0.90, age_days=1.0)
        assert r.decayed_confidence < 0.90
        assert r.decayed_confidence > 0.89

    def test_old_record_significant_decay(self):
        r = DecayEngine.compute_decay("m1", 0.90, age_days=30.0)
        assert r.decayed_confidence < 0.80

    def test_very_old_hits_floor(self):
        r = DecayEngine.compute_decay("m1", 0.90, age_days=200.0)
        assert r.decayed_confidence == DECAY_FLOOR

    def test_stale_flag_after_7_days(self):
        r = DecayEngine.compute_decay("m1", 0.90, age_days=8.0)
        assert r.is_stale

    def test_not_stale_under_7_days(self):
        r = DecayEngine.compute_decay("m1", 0.90, age_days=5.0)
        assert not r.is_stale


class TestSupersededCollapse:
    def test_superseded_collapses_to_target(self):
        r = DecayEngine.compute_decay("m1", 0.95, age_days=0.0, is_superseded=True)
        assert r.decayed_confidence == SUPERSEDED_CONFIDENCE

    def test_superseded_overrides_age(self):
        r = DecayEngine.compute_decay("m1", 0.95, age_days=100.0, is_superseded=True)
        assert r.decayed_confidence == SUPERSEDED_CONFIDENCE

    def test_superseded_is_stale(self):
        r = DecayEngine.compute_decay("m1", 0.95, age_days=0.0, is_superseded=True)
        assert r.is_stale


class TestBounds:
    def test_never_below_floor(self):
        r = DecayEngine.compute_decay("m1", 0.10, age_days=1000.0)
        assert r.decayed_confidence >= DECAY_FLOOR

    def test_never_above_1(self):
        r = DecayEngine.compute_decay("m1", 1.0, age_days=0.0)
        assert r.decayed_confidence <= 1.0

    def test_zero_age_no_decay(self):
        r = DecayEngine.compute_decay("m1", 0.80, age_days=0.0)
        assert r.decayed_confidence == 0.80


class TestBatchDecay:
    def test_batch_processes_all(self):
        records = [
            {"memory_id": "m1", "confidence": 0.9, "memory_age_days": 5.0},
            {"memory_id": "m2", "confidence": 0.5, "memory_age_days": 20.0, "is_superseded": True},
        ]
        results = DecayEngine.batch_decay(records)
        assert len(results) == 2
        assert results[1].decayed_confidence == SUPERSEDED_CONFIDENCE


class TestDecayProperties:
    def test_assessment_is_frozen(self):
        r = DecayEngine.compute_decay("m1", 0.9, 1.0)
        with pytest.raises(AttributeError):
            r.decayed_confidence = 0.5

    def test_deterministic(self):
        r1 = DecayEngine.compute_decay("m1", 0.9, 10.0)
        r2 = DecayEngine.compute_decay("m1", 0.9, 10.0)
        assert r1.decayed_confidence == r2.decayed_confidence

    def test_has_rationale(self):
        r = DecayEngine.compute_decay("m1", 0.9, 10.0)
        assert r.rationale
