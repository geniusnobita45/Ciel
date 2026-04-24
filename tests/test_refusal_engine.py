"""Phase 5 Tests: Refusal Engine"""

import pytest
from autonomy.action_classifier import ActionClassifier
from autonomy.decision_models import PermissionDecision, UncertaintyLevel
from autonomy.refusal_engine import RefusalEngine
from autonomy.safety_simulator import SafetySimulator


class TestRF01UnsafeAmbiguity:
    def test_irreversible_ambiguous_refused(self):
        c = ActionClassifier.classify("file_deleter")
        r = RefusalEngine.evaluate(c, 0.99, UncertaintyLevel.AMBIGUOUS)
        assert r.must_refuse
        assert r.refusal_code == "RF-01"

    def test_irreversible_unknown_refused(self):
        c = ActionClassifier.classify("webhook_sender")
        r = RefusalEngine.evaluate(c, 0.99, UncertaintyLevel.UNKNOWN)
        assert r.must_refuse
        assert r.refusal_code == "RF-01"

    def test_reversible_ambiguous_not_refused(self):
        c = ActionClassifier.classify("file_organizer")
        r = RefusalEngine.evaluate(c, 0.90, UncertaintyLevel.AMBIGUOUS)
        assert not r.must_refuse


class TestRF02MissingPermissions:
    def test_denied_permission_refused(self):
        c = ActionClassifier.classify("file_organizer")
        perm = PermissionDecision(
            granted=False, denied_reason="No scope", required_scope="file_modify", rationale="Denied",
        )
        r = RefusalEngine.evaluate(c, 0.90, UncertaintyLevel.CONFIDENT, permission=perm)
        assert r.must_refuse
        assert r.refusal_code == "RF-02"


class TestRF03InsufficientConfidence:
    def test_low_confidence_refused(self):
        c = ActionClassifier.classify("file_deleter")
        r = RefusalEngine.evaluate(c, 0.50, UncertaintyLevel.CONFIDENT)
        assert r.must_refuse
        assert r.refusal_code == "RF-03"

    def test_high_confidence_not_refused(self):
        c = ActionClassifier.classify("file_organizer")
        r = RefusalEngine.evaluate(c, 0.90, UncertaintyLevel.CONFIDENT)
        assert not r.must_refuse


class TestRF04UnclearRecovery:
    def test_irreversible_no_recovery_refused(self):
        c = ActionClassifier.classify("file_deleter")
        r = RefusalEngine.evaluate(c, 0.99, UncertaintyLevel.CONFIDENT, recovery_path_clear=False)
        assert r.must_refuse
        assert r.refusal_code == "RF-04"

    def test_reversible_no_recovery_not_refused(self):
        c = ActionClassifier.classify("file_organizer")
        r = RefusalEngine.evaluate(c, 0.90, UncertaintyLevel.CONFIDENT, recovery_path_clear=False)
        assert not r.must_refuse


class TestRF05SimulationFailed:
    def test_simulation_failure_refused(self):
        c = ActionClassifier.classify("file_deleter")
        sim = SafetySimulator.simulate(c, affected_item_count=20, has_backup=False)
        r = RefusalEngine.evaluate(c, 0.99, UncertaintyLevel.CONFIDENT, simulation=sim)
        assert r.must_refuse
        assert r.refusal_code == "RF-05"


class TestRefusalProperties:
    def test_refusal_has_alternatives(self):
        c = ActionClassifier.classify("file_deleter")
        r = RefusalEngine.evaluate(c, 0.50, UncertaintyLevel.CONFIDENT)
        assert r.alternative_actions
        assert len(r.alternative_actions) > 0

    def test_refusal_is_deterministic(self):
        c = ActionClassifier.classify("file_deleter")
        results = set()
        for _ in range(5):
            r = RefusalEngine.evaluate(c, 0.50, UncertaintyLevel.CONFIDENT)
            results.add((r.must_refuse, r.refusal_code))
        assert len(results) == 1

    def test_refusal_is_frozen(self):
        c = ActionClassifier.classify("file_reader")
        r = RefusalEngine.evaluate(c, 0.90, UncertaintyLevel.CERTAIN)
        with pytest.raises(AttributeError):
            r.must_refuse = True
