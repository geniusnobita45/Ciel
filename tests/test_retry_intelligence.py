"""Phase 6 Tests: Retry Intelligence"""
import pytest
from learning.retry_intelligence import RetryIntelligence
from learning.learning_models import RetryClassification


def _hist(status="failed", reason="timeout", retries=1):
    return {"final_status": status, "failure_reason": reason, "retries": retries, "executed_at": "2026-01-01"}


class TestRetryLoopDetection:
    def test_detects_loop(self):
        history = [_hist(reason="conn_error") for _ in range(5)]
        r = RetryIntelligence.assess("deploy", history, "conn_error")
        assert r.is_loop
        assert r.classification == RetryClassification.ESCALATE_INSTEAD

    def test_no_loop_with_varied_reasons(self):
        history = [
            _hist(reason="conn_error"),
            _hist(reason="timeout"),
            _hist(reason="disk_full"),
        ]
        r = RetryIntelligence.assess("deploy", history, "new_reason")
        assert not r.is_loop

    def test_no_loop_with_success(self):
        history = [_hist("success", reason=None)]
        r = RetryIntelligence.assess("deploy", history)
        assert r.classification == RetryClassification.RETRY_WORTHY


class TestEscalationRecommendation:
    def test_recommends_escalation_on_loop(self):
        history = [_hist(reason="same") for _ in range(5)]
        r = RetryIntelligence.assess("deploy", history, "same")
        assert "ESCALATE" in r.recommended_action

    def test_not_retry_worthy_without_evidence(self):
        history = [_hist(reason="err") for _ in range(3)]
        r = RetryIntelligence.assess("deploy", history, "err")
        assert r.classification in (
            RetryClassification.NOT_RETRY_WORTHY,
            RetryClassification.ESCALATE_INSTEAD,
        )


class TestBoundedRetryLogic:
    def test_empty_history_allows_retry(self):
        r = RetryIntelligence.assess("deploy", [])
        assert r.classification == RetryClassification.RETRY_WORTHY

    def test_new_evidence_allows_retry(self):
        history = [_hist(reason="old_error")]
        r = RetryIntelligence.assess("deploy", history, "new_error")
        assert r.classification == RetryClassification.RETRY_WORTHY
        assert r.has_new_evidence

    def test_consecutive_count_correct(self):
        history = [_hist() for _ in range(4)]
        r = RetryIntelligence.assess("deploy", history, "timeout")
        assert r.consecutive_failures == 4


class TestRetryProperties:
    def test_assessment_is_frozen(self):
        r = RetryIntelligence.assess("deploy", [])
        with pytest.raises(AttributeError):
            r.is_loop = True

    def test_deterministic(self):
        history = [_hist(reason="err") for _ in range(5)]
        r1 = RetryIntelligence.assess("deploy", history, "err")
        r2 = RetryIntelligence.assess("deploy", history, "err")
        assert r1.classification == r2.classification
        assert r1.is_loop == r2.is_loop

    def test_has_rationale(self):
        r = RetryIntelligence.assess("deploy", [_hist()], "err")
        assert r.rationale
        assert len(r.rationale) > 10
