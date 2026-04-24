"""Phase 7 Tests: Recovery Audit"""
import pytest
from recovery.recovery_audit import RecoveryAudit
from recovery.recovery_models import (
    FailureClassification, FailureEvent, FailureType,
    RecoveryDecision, RecoveryExecutionResult, RecoveryPlan,
    RecoveryStrategy, RecoveryVerdict, RollbackAssessment, RollbackStatus,
)


def _event():
    return FailureEvent(step_index=0, step_name="test", error_type="err", error_message="fail")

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

def _plan():
    return RecoveryPlan(
        strategy=RecoveryStrategy.ROLLBACK, rollback=_rollback(),
        compensation=None, requires_operator=False,
        rationale="test", constitutional_basis="test",
    )

def _decision():
    return RecoveryDecision(
        verdict=RecoveryVerdict.ALLOW, plan=_plan(), failure=_classification(),
        rationale="test", constitutional_basis="test",
    )

def _result():
    return RecoveryExecutionResult(
        executed=True, strategy_used=RecoveryStrategy.ROLLBACK,
        rollback_succeeded=True, compensation_succeeded=None,
        rationale="test",
    )


class TestAuditRecord:
    def test_creates_complete_record(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(), _result(),
        )
        assert a.failure_event is not None
        assert a.classification is not None
        assert a.recovery_plan is not None
        assert a.decision is not None

    def test_has_rationale(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(), _result(),
        )
        assert a.rationale
        assert "TRANSIENT" in a.rationale

    def test_records_operator_override(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(), _result(),
            operator_override=True, override_reason="Emergency",
        )
        assert a.operator_override
        assert a.override_reason == "Emergency"
        assert "OPERATOR OVERRIDE" in a.rationale


class TestCompletenessValidation:
    def test_complete_record_passes(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(), _result(),
        )
        valid, missing = RecoveryAudit.validate_completeness(a)
        assert valid
        assert len(missing) == 0

    def test_override_without_reason_fails(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(), _result(),
            operator_override=True, override_reason=None,
        )
        valid, missing = RecoveryAudit.validate_completeness(a)
        assert not valid
        assert any("override_reason" in m for m in missing)


class TestAuditProperties:
    def test_frozen(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(),
        )
        with pytest.raises(AttributeError):
            a.rationale = "hacked"

    def test_deterministic(self):
        e, c, rb, p, d, r = _event(), _classification(), _rollback(), _plan(), _decision(), _result()
        a1 = RecoveryAudit.record(e, c, rb, None, p, d, r)
        a2 = RecoveryAudit.record(e, c, rb, None, p, d, r)
        assert a1.rationale == a2.rationale

    def test_no_execution_result_valid(self):
        a = RecoveryAudit.record(
            _event(), _classification(), _rollback(), None, _plan(), _decision(),
        )
        assert a.execution_result is None
        valid, _ = RecoveryAudit.validate_completeness(a)
        assert valid
