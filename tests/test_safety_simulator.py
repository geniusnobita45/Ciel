"""Phase 5 Tests: Safety Simulator"""

import pytest
from autonomy.action_classifier import ActionClassifier
from autonomy.safety_simulator import SafetySimulator


class TestBlastRadius:
    def test_wide_blast_no_rollback_refuses(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, affected_item_count=15, has_backup=False)
        assert not r.safe_to_proceed
        assert r.requires_escalation
        assert "REFUSE" in r.rationale

    def test_small_blast_with_backup_passes(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, affected_item_count=2, has_backup=True)
        assert r.safe_to_proceed

    def test_moderate_blast_no_rollback_escalates(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, affected_item_count=5, has_backup=False)
        assert not r.safe_to_proceed
        assert r.requires_escalation


class TestContradictionRisk:
    def test_contradiction_irreversible_escalates(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, has_contradictions=True)
        assert not r.safe_to_proceed
        assert "ESCALATE" in r.rationale

    def test_contradiction_reversible_passes(self):
        c = ActionClassifier.classify("file_organizer")
        r = SafetySimulator.simulate(c, has_contradictions=True)
        assert r.safe_to_proceed


class TestStaleMemory:
    def test_stale_memory_destructive_escalates(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, memory_age_days=14.0, has_backup=True)
        assert not r.safe_to_proceed
        assert "Stale memory" in r.rationale

    def test_fresh_memory_passes(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, memory_age_days=1.0, has_backup=True)
        assert r.safe_to_proceed


class TestRollbackAnalysis:
    def test_destructive_no_backup_impossible_rollback(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, has_backup=False)
        assert r.rollback_cost == "impossible"

    def test_destructive_with_backup_low_rollback(self):
        c = ActionClassifier.classify("file_deleter")
        r = SafetySimulator.simulate(c, has_backup=True)
        assert r.rollback_cost == "low"

    def test_reversible_always_has_rollback(self):
        c = ActionClassifier.classify("file_organizer")
        r = SafetySimulator.simulate(c)
        assert r.rollback_exists
        assert r.rollback_cost == "low"

    def test_result_is_frozen(self):
        c = ActionClassifier.classify("file_reader")
        r = SafetySimulator.simulate(c)
        with pytest.raises(AttributeError):
            r.safe_to_proceed = False
