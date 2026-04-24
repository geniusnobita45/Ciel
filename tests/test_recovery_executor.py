"""Phase 7 Tests: Recovery Executor"""
import pytest
from recovery.recovery_executor import RecoveryExecutor
from recovery.recovery_models import (
    FailureClassification, FailureType, RecoveryDecision, RecoveryPlan,
    RecoveryStrategy, RecoveryVerdict, RollbackAssessment, RollbackStatus,
    CompensationPlan,
)


def _classification():
    return FailureClassification(
        failure_type=FailureType.TRANSIENT, severity="LOW",
        is_recoverable=True, retry_eligible=True,
        requires_escalation=False, rationale="test",
    )

def _rollback():
    return RollbackAssessment(
        status=RollbackStatus.VERIFIED_SAFE, checkpoint_valid=True,
        restoration_viable=True, rollback_atomic=True,
        dependencies_consistent=True, rationale="test", constitutional_basis="test",
    )

def _plan(strategy=RecoveryStrategy.ROLLBACK, comp=None):
    return RecoveryPlan(
        strategy=strategy, rollback=_rollback(), compensation=comp,
        requires_operator=False, rationale="test", constitutional_basis="test",
    )

def _decision(verdict=RecoveryVerdict.ALLOW, plan=None):
    return RecoveryDecision(
        verdict=verdict, plan=plan or _plan(), failure=_classification(),
        rationale="test", constitutional_basis="test",
    )


class TestGateEnforcement:
    def test_refuses_non_allow(self):
        d = _decision(RecoveryVerdict.BLOCK)
        r = RecoveryExecutor.execute(d)
        assert not r.executed

    def test_refuses_escalate(self):
        d = _decision(RecoveryVerdict.ESCALATE)
        r = RecoveryExecutor.execute(d)
        assert not r.executed

    def test_refuses_refuse(self):
        d = _decision(RecoveryVerdict.REFUSE)
        r = RecoveryExecutor.execute(d)
        assert not r.executed


class TestRollbackExecution:
    def test_rollback_executes(self):
        r = RecoveryExecutor.execute(_decision())
        assert r.executed
        assert r.strategy_used == RecoveryStrategy.ROLLBACK
        assert r.rollback_succeeded


class TestCompensationExecution:
    def test_compensation_executes(self):
        comp = CompensationPlan(
            actions=("restore_file",), requires_permission=False,
            requires_checkpoint=True, requires_simulation=False,
            safer_than_rollback=True, blast_radius=1,
            rationale="test", constitutional_basis="test",
            refusal_conditions=("test",),
        )
        plan = _plan(RecoveryStrategy.COMPENSATION, comp=comp)
        r = RecoveryExecutor.execute(_decision(plan=plan))
        assert r.executed
        assert r.strategy_used == RecoveryStrategy.COMPENSATION
        assert r.compensation_succeeded


class TestRetryExecution:
    def test_retry_executes(self):
        plan = RecoveryPlan(
            strategy=RecoveryStrategy.RETRY_WITH_EVIDENCE,
            rollback=_rollback(), compensation=None,
            requires_operator=False, rationale="test",
            evidence={"hypothesis": "server restarted"},
            constitutional_basis="test",
        )
        r = RecoveryExecutor.execute(_decision(plan=plan))
        assert r.executed
        assert r.strategy_used == RecoveryStrategy.RETRY_WITH_EVIDENCE


class TestExecutorProperties:
    def test_frozen(self):
        r = RecoveryExecutor.execute(_decision())
        with pytest.raises(AttributeError):
            r.executed = False

    def test_has_replay_data(self):
        r = RecoveryExecutor.execute(_decision())
        assert r.replay_data
        assert "strategy" in r.replay_data

    def test_has_rationale(self):
        r = RecoveryExecutor.execute(_decision())
        assert r.rationale

    def test_deterministic(self):
        d = _decision()
        r1 = RecoveryExecutor.execute(d)
        r2 = RecoveryExecutor.execute(d)
        assert r1.executed == r2.executed
        assert r1.strategy_used == r2.strategy_used
