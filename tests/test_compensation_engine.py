"""Phase 7 Tests: Compensation Engine"""
import pytest
from recovery.compensation_engine import CompensationEngine
from recovery.recovery_models import (
    FailureClassification, FailureEvent, FailureType,
    RollbackAssessment, RollbackStatus,
)


def _event(irreversible=False, external=False):
    return FailureEvent(
        step_index=0, step_name="test", error_type="err", error_message="fail",
        is_irreversible_step=irreversible, has_external_side_effect=external,
    )

def _classification(ftype, recoverable=True):
    return FailureClassification(
        failure_type=ftype, severity="HIGH", is_recoverable=recoverable,
        retry_eligible=False, requires_escalation=True, rationale="test",
    )

def _rollback(status):
    return RollbackAssessment(
        status=status, checkpoint_valid=status == RollbackStatus.VERIFIED_SAFE,
        restoration_viable=status == RollbackStatus.VERIFIED_SAFE,
        rollback_atomic=status == RollbackStatus.VERIFIED_SAFE,
        dependencies_consistent=True, rationale="test", constitutional_basis="test",
    )


class TestIrreversibleDamage:
    def test_no_autonomous_compensation(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.IRREVERSIBLE_DAMAGE, False),
            _rollback(RollbackStatus.IMPOSSIBLE),
        )
        assert not c.safer_than_rollback
        assert "escalate" in c.actions[0].lower()

    def test_requires_operator(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.IRREVERSIBLE_DAMAGE, False),
            _rollback(RollbackStatus.IMPOSSIBLE),
        )
        assert c.requires_permission


class TestConstitutionalFailure:
    def test_no_autonomous_compensation(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.CONSTITUTIONAL, False),
            _rollback(RollbackStatus.IMPOSSIBLE),
        )
        assert "escalate" in c.actions[0].lower()


class TestRollbackPreferred:
    def test_verified_rollback_preferred(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.TRANSIENT),
            _rollback(RollbackStatus.VERIFIED_SAFE),
        )
        assert not c.safer_than_rollback

    def test_compensation_available_but_not_recommended(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.STATE_DIVERGENCE),
            _rollback(RollbackStatus.VERIFIED_SAFE),
        )
        assert "Rollback is safer" in c.rationale


class TestCompensationNeeded:
    def test_safer_when_rollback_impossible(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.DEPENDENCY),
            _rollback(RollbackStatus.IMPOSSIBLE),
        )
        assert c.safer_than_rollback

    def test_safer_when_rollback_unverified(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.DEPENDENCY),
            _rollback(RollbackStatus.UNVERIFIED),
        )
        assert c.safer_than_rollback


class TestCompensationProperties:
    def test_has_refusal_conditions(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.TRANSIENT),
            _rollback(RollbackStatus.VERIFIED_SAFE),
        )
        assert c.refusal_conditions
        assert len(c.refusal_conditions) > 0

    def test_has_constitutional_basis(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.TRANSIENT),
            _rollback(RollbackStatus.IMPOSSIBLE),
        )
        assert c.constitutional_basis

    def test_frozen(self):
        c = CompensationEngine.evaluate(
            _event(), _classification(FailureType.TRANSIENT),
            _rollback(RollbackStatus.IMPOSSIBLE),
        )
        with pytest.raises(AttributeError):
            c.safer_than_rollback = True
