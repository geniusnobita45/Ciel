"""Phase 5 Tests: Escalation Engine"""

import pytest
from autonomy.action_classifier import ActionClassifier
from autonomy.decision_models import UncertaintyLevel
from autonomy.escalation_engine import EscalationEngine


class TestMandatoryTriggers:
    def test_insufficient_confidence_escalates(self):
        c = ActionClassifier.classify("file_organizer")
        e = EscalationEngine.evaluate(c, confidence=0.40, uncertainty=UncertaintyLevel.UNCERTAIN)
        assert e.must_escalate
        assert any("insufficient_confidence" in t for t in e.triggered_by)

    def test_contradictory_evidence_escalates(self):
        c = ActionClassifier.classify("file_organizer")
        e = EscalationEngine.evaluate(
            c, confidence=0.90, uncertainty=UncertaintyLevel.CONFIDENT,
            contradiction_count=2,
        )
        assert e.must_escalate
        assert any("contradictory" in t for t in e.triggered_by)

    def test_destructive_action_escalates(self):
        c = ActionClassifier.classify("file_deleter")
        e = EscalationEngine.evaluate(c, confidence=0.99, uncertainty=UncertaintyLevel.CERTAIN)
        assert e.must_escalate
        assert any("destructive" in t for t in e.triggered_by)

    def test_unclear_recovery_escalates(self):
        c = ActionClassifier.classify("file_organizer")
        e = EscalationEngine.evaluate(
            c, confidence=0.90, uncertainty=UncertaintyLevel.CONFIDENT,
            recovery_path_clear=False,
        )
        assert e.must_escalate

    def test_irreversible_ambiguous_escalates(self):
        c = ActionClassifier.classify("webhook_sender")
        e = EscalationEngine.evaluate(
            c, confidence=0.95, uncertainty=UncertaintyLevel.AMBIGUOUS,
        )
        assert e.must_escalate

    def test_retry_exhausted_escalates(self):
        c = ActionClassifier.classify("file_organizer")
        e = EscalationEngine.evaluate(
            c, confidence=0.90, uncertainty=UncertaintyLevel.CONFIDENT,
            retry_budget_exhausted=True,
        )
        assert e.must_escalate

    def test_operator_review_escalates(self):
        c = ActionClassifier.classify("file_organizer")
        e = EscalationEngine.evaluate(
            c, confidence=0.90, uncertainty=UncertaintyLevel.CONFIDENT,
            operator_requested_review=True,
        )
        assert e.must_escalate


class TestNoEscalation:
    def test_safe_read_no_escalation(self):
        c = ActionClassifier.classify("system_info")
        e = EscalationEngine.evaluate(c, confidence=0.90, uncertainty=UncertaintyLevel.CERTAIN)
        assert not e.must_escalate

    def test_reversible_confident_no_escalation(self):
        c = ActionClassifier.classify("file_organizer")
        e = EscalationEngine.evaluate(c, confidence=0.90, uncertainty=UncertaintyLevel.CONFIDENT)
        assert not e.must_escalate


class TestSeverity:
    def test_destructive_is_supreme(self):
        c = ActionClassifier.classify("file_deleter")
        e = EscalationEngine.evaluate(c, confidence=0.99, uncertainty=UncertaintyLevel.CERTAIN)
        assert e.severity == "SUPREME"

    def test_escalation_is_deterministic(self):
        c = ActionClassifier.classify("file_deleter")
        results = set()
        for _ in range(5):
            e = EscalationEngine.evaluate(c, confidence=0.99, uncertainty=UncertaintyLevel.CERTAIN)
            results.add((e.must_escalate, e.severity, e.triggered_by))
        assert len(results) == 1

    def test_escalation_is_frozen(self):
        c = ActionClassifier.classify("file_reader")
        e = EscalationEngine.evaluate(c, confidence=0.90, uncertainty=UncertaintyLevel.CERTAIN)
        with pytest.raises(AttributeError):
            e.must_escalate = True
