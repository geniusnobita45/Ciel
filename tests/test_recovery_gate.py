"""Phase 7 Tests: Recovery Gate"""
import pytest
from recovery.recovery_models import (
    FailureClassification, FailureType, RecoveryPlan, RecoveryStrategy,
    RecoveryVerdict, RollbackAssessment, RollbackStatus, CompensationPlan,
)
from recovery.recovery_gate import RecoveryGate


def _classification(ftype=FailureType.TRANSIENT):
    return FailureClassification(
        failure_type=ftype, severity="HIGH", is_recoverable=True,
        retry_eligible=False, requires_escalation=False, rationale="test",
    )

def _rollback(status=RollbackStatus.VERIFIED_SAFE):
    return RollbackAssessment(
        status=status, checkpoint_valid=status == RollbackStatus.VERIFIED_SAFE,
        restoration_viable=True, rollback_atomic=True,
        dependencies_consistent=True, rationale="test", constitutional_basis="test",
    )

def _plan(strategy=RecoveryStrategy.ROLLBACK, requires_op=False, rollback=None, comp=None):
    return RecoveryPlan(
        strategy=strategy, rollback=rollback or _rollback(),
        compensation=comp, requires_operator=requires_op,
        rationale="test", constitutional_basis="test",
    )


class TestAllowVerdict:
    def test_safe_rollback_allowed(self):
        d = RecoveryGate.enforce(_plan(), _classification())
        assert d.verdict == RecoveryVerdict.ALLOW

    def test_allowed_has_rationale(self):
        d = RecoveryGate.enforce(_plan(), _classification())
        assert d.rationale


class TestBlockVerdict:
    def test_constitutional_blocked_without_operator(self):
        d = RecoveryGate.enforce(
            _plan(requires_op=True), _classification(FailureType.CONSTITUTIONAL),
        )
        assert d.verdict == RecoveryVerdict.BLOCK

    def test_irreversible_blocked_without_operator(self):
        d = RecoveryGate.enforce(
            _plan(requires_op=True), _classification(FailureType.IRREVERSIBLE_DAMAGE),
        )
        assert d.verdict == RecoveryVerdict.BLOCK

    def test_blocked_with_operator_allowed(self):
        d = RecoveryGate.enforce(
            _plan(requires_op=True),
            _classification(FailureType.CONSTITUTIONAL),
            operator_approved=True,
        )
        # With operator approval, constitutional block is lifted
        assert d.verdict != RecoveryVerdict.BLOCK


class TestRefuseVerdict:
    def test_invalid_checkpoint_refused(self):
        d = RecoveryGate.enforce(
            _plan(rollback=_rollback(RollbackStatus.UNVERIFIED)),
            _classification(),
        )
        assert d.verdict == RecoveryVerdict.REFUSE

    def test_permissions_revoked_refused(self):
        d = RecoveryGate.enforce(
            _plan(), _classification(), permissions_valid=False,
        )
        assert d.verdict == RecoveryVerdict.REFUSE


class TestEscalateVerdict:
    def test_operator_required_escalates(self):
        d = RecoveryGate.enforce(
            _plan(requires_op=True), _classification(),
        )
        assert d.verdict == RecoveryVerdict.ESCALATE

    def test_state_unverified_escalates(self):
        d = RecoveryGate.enforce(
            _plan(), _classification(), state_verified=False,
        )
        assert d.verdict == RecoveryVerdict.ESCALATE

    def test_contradictory_state_escalates(self):
        d = RecoveryGate.enforce(
            _plan(), _classification(), contradiction_free=False,
        )
        assert d.verdict == RecoveryVerdict.ESCALATE


class TestGateProperties:
    def test_frozen(self):
        d = RecoveryGate.enforce(_plan(), _classification())
        with pytest.raises(AttributeError):
            d.verdict = RecoveryVerdict.BLOCK

    def test_deterministic(self):
        p = _plan()
        c = _classification()
        d1 = RecoveryGate.enforce(p, c)
        d2 = RecoveryGate.enforce(p, c)
        assert d1.verdict == d2.verdict

    def test_has_constitutional_basis(self):
        d = RecoveryGate.enforce(
            _plan(requires_op=True), _classification(FailureType.CONSTITUTIONAL),
        )
        assert d.constitutional_basis

    def test_triggers_listed(self):
        d = RecoveryGate.enforce(
            _plan(requires_op=True), _classification(FailureType.CONSTITUTIONAL),
        )
        assert len(d.escalation_triggers) > 0
