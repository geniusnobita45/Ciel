"""Phase 7 Tests: Recovery Planner"""
import pytest
from recovery.recovery_planner import RecoveryPlanner
from recovery.recovery_models import FailureEvent, RecoveryStrategy


def _event(error_type="timeout", msg="timed out", irreversible=False, external=False, retries=0):
    return FailureEvent(
        step_index=0, step_name="test", error_type=error_type,
        error_message=msg, is_irreversible_step=irreversible,
        has_external_side_effect=external, retry_count=retries,
    )


class TestConstitutionalEscalation:
    def test_constitutional_always_escalates(self):
        p = RecoveryPlanner.generate(_event("constitutional_violation", "invariant"))
        assert p.strategy == RecoveryStrategy.ESCALATE
        assert p.requires_operator

    def test_irreversible_damage_escalates(self):
        p = RecoveryPlanner.generate(_event("error", "fail", irreversible=True, external=True))
        assert p.strategy == RecoveryStrategy.ESCALATE


class TestRollbackPreference:
    def test_verified_rollback_chosen(self):
        p = RecoveryPlanner.generate(
            _event("timeout"),
            checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
        )
        assert p.strategy == RecoveryStrategy.ROLLBACK

    def test_rollback_has_rationale(self):
        p = RecoveryPlanner.generate(
            _event("timeout"),
            checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
        )
        assert "Verified rollback" in p.rationale


class TestRetryGovernance:
    def test_retry_with_new_evidence(self):
        p = RecoveryPlanner.generate(
            _event("timeout"),
            has_new_evidence=True, causal_hypothesis="Server was restarted",
        )
        assert p.strategy == RecoveryStrategy.RETRY_WITH_EVIDENCE

    def test_no_retry_without_evidence(self):
        p = RecoveryPlanner.generate(
            _event("timeout"),
            has_new_evidence=False,
        )
        assert p.strategy != RecoveryStrategy.RETRY_WITH_EVIDENCE

    def test_no_retry_without_hypothesis(self):
        p = RecoveryPlanner.generate(
            _event("timeout"),
            has_new_evidence=True, causal_hypothesis=None,
        )
        assert p.strategy != RecoveryStrategy.RETRY_WITH_EVIDENCE


class TestPartialRollback:
    def test_partial_escalates(self):
        p = RecoveryPlanner.generate(
            _event("error"),
            checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
            irreversible_actions_taken=("deleted_file",),
        )
        assert p.strategy == RecoveryStrategy.ESCALATE
        assert p.requires_operator


class TestCompensationFallback:
    def test_compensation_when_rollback_impossible(self):
        p = RecoveryPlanner.generate(
            _event("dependency_unavailable"),
            checkpoint_exists=False,
        )
        assert p.strategy == RecoveryStrategy.COMPENSATION


class TestDefaultRefusal:
    def test_unknown_failure_refuses(self):
        p = RecoveryPlanner.generate(
            _event("mystery_error", "unknown"),
            checkpoint_exists=False,
        )
        # Unknown → HIGH severity → compensation or refuse
        assert p.strategy in (RecoveryStrategy.REFUSE, RecoveryStrategy.COMPENSATION, RecoveryStrategy.ESCALATE)


class TestPlanProperties:
    def test_frozen(self):
        p = RecoveryPlanner.generate(_event("timeout"))
        with pytest.raises(AttributeError):
            p.strategy = RecoveryStrategy.ROLLBACK

    def test_has_constitutional_basis(self):
        p = RecoveryPlanner.generate(_event("timeout"))
        assert p.constitutional_basis

    def test_deterministic(self):
        e = _event("timeout")
        p1 = RecoveryPlanner.generate(e, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True)
        p2 = RecoveryPlanner.generate(e, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True)
        assert p1.strategy == p2.strategy
