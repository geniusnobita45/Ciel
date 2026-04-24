"""Phase 7 Tests: Failure Classifier"""
import pytest
from recovery.failure_classifier import FailureClassifier
from recovery.recovery_models import FailureEvent, FailureType


def _event(error_type="unknown", msg="error", irreversible=False, external=False,
           retries=0, pre=None, post=None):
    return FailureEvent(
        step_index=0, step_name="test_step", error_type=error_type,
        error_message=msg, pre_state=pre or {}, post_state=post or {},
        is_irreversible_step=irreversible, has_external_side_effect=external,
        retry_count=retries,
    )


class TestConstitutionalFailure:
    def test_constitutional_keyword_detected(self):
        c = FailureClassifier.analyze(_event("constitutional_violation", "invariant broken"))
        assert c.failure_type == FailureType.CONSTITUTIONAL
        assert c.severity == "SUPREME"
        assert not c.is_recoverable
        assert c.requires_escalation

    def test_invariant_keyword_detected(self):
        c = FailureClassifier.analyze(_event("invariant_check", "failed"))
        assert c.failure_type == FailureType.CONSTITUTIONAL


class TestIrreversibleDamage:
    def test_irreversible_with_external(self):
        c = FailureClassifier.analyze(_event("error", "fail", irreversible=True, external=True))
        assert c.failure_type == FailureType.IRREVERSIBLE_DAMAGE
        assert c.severity == "CRITICAL"
        assert not c.retry_eligible


class TestPermissionFailure:
    def test_permission_denied(self):
        c = FailureClassifier.analyze(_event("permission_denied"))
        assert c.failure_type == FailureType.PERMISSION
        assert not c.retry_eligible

    def test_access_denied(self):
        c = FailureClassifier.analyze(_event("access_denied"))
        assert c.failure_type == FailureType.PERMISSION


class TestStateDivergence:
    def test_state_mismatch_irreversible(self):
        c = FailureClassifier.analyze(_event(
            "error", "fail", irreversible=True,
            pre={"a": 1}, post={"a": 2},
        ))
        assert c.failure_type == FailureType.STATE_DIVERGENCE
        assert c.severity == "CRITICAL"

    def test_state_mismatch_reversible(self):
        c = FailureClassifier.analyze(_event(
            "error", "fail", pre={"a": 1}, post={"a": 2},
        ))
        assert c.failure_type == FailureType.STATE_DIVERGENCE
        assert c.is_recoverable


class TestDependencyFailure:
    def test_dependency_unavailable(self):
        c = FailureClassifier.analyze(_event("dependency_unavailable"))
        assert c.failure_type == FailureType.DEPENDENCY
        assert c.retry_eligible

    def test_connection_refused(self):
        c = FailureClassifier.analyze(_event("connection_refused"))
        assert c.failure_type == FailureType.DEPENDENCY


class TestTransientFailure:
    def test_timeout(self):
        c = FailureClassifier.analyze(_event("timeout"))
        assert c.failure_type == FailureType.TRANSIENT
        assert c.retry_eligible

    def test_retry_budget_exhausted(self):
        c = FailureClassifier.analyze(_event("timeout", retries=5))
        assert c.failure_type == FailureType.TRANSIENT
        assert not c.retry_eligible
        assert c.requires_escalation


class TestContradictionFailure:
    def test_contradiction_detected(self):
        c = FailureClassifier.analyze(_event("contradiction_found"))
        assert c.failure_type == FailureType.CONTRADICTION
        assert c.requires_escalation


class TestUnknownFailure:
    def test_unknown_defaults_upward(self):
        c = FailureClassifier.analyze(_event("xyz_totally_new_error", "something broke"))
        assert c.severity == "HIGH"
        assert not c.is_recoverable
        assert c.requires_escalation

    def test_unknown_never_safe(self):
        c = FailureClassifier.analyze(_event("mystery"))
        assert not c.retry_eligible


class TestClassificationProperties:
    def test_frozen(self):
        c = FailureClassifier.analyze(_event("timeout"))
        with pytest.raises(AttributeError):
            c.severity = "LOW"

    def test_has_rationale(self):
        c = FailureClassifier.analyze(_event("timeout"))
        assert c.rationale
        assert len(c.rationale) > 10

    def test_deterministic(self):
        e = _event("timeout", retries=2)
        c1 = FailureClassifier.analyze(e)
        c2 = FailureClassifier.analyze(e)
        assert c1.failure_type == c2.failure_type
        assert c1.severity == c2.severity
