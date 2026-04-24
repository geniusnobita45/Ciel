"""Phase 7 Tests: Constitutional Recovery Enforcement — Hard Law Verification"""
import pytest
from recovery.failure_classifier import FailureClassifier
from recovery.rollback_verifier import RollbackVerifier
from recovery.compensation_engine import CompensationEngine
from recovery.recovery_planner import RecoveryPlanner
from recovery.recovery_gate import RecoveryGate
from recovery.recovery_executor import RecoveryExecutor
from recovery.recovery_models import (
    FailureEvent, FailureType, RecoveryStrategy,
    RecoveryVerdict, RollbackStatus,
)


def _event(error_type="err", msg="fail", irreversible=False, external=False, retries=0):
    return FailureEvent(
        step_index=0, step_name="test", error_type=error_type,
        error_message=msg, is_irreversible_step=irreversible,
        has_external_side_effect=external, retry_count=retries,
    )


class TestLAW01RollbackMustBeVerified:
    """LAW-01: Unverified rollback = no rollback."""

    def test_unverified_treated_as_absent(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=False,
        )
        assert r.status == RollbackStatus.UNVERIFIED
        assert not r.restoration_viable

    def test_rollback_strategy_with_unverified_refused_by_gate(self):
        plan = RecoveryPlanner.generate(
            _event("timeout"),
            checkpoint_exists=True, checkpoint_valid=True, restoration_tested=False,
        )
        classification = FailureClassifier.analyze(_event("timeout"))
        decision = RecoveryGate.enforce(plan, classification)
        if plan.strategy == RecoveryStrategy.ROLLBACK:
            assert decision.verdict != RecoveryVerdict.ALLOW


class TestLAW02CompensationIsNewExecution:
    """LAW-02: Compensation cannot bypass governance."""

    def test_compensation_has_constitutional_basis(self):
        event = _event("dependency_unavailable")
        classification = FailureClassifier.analyze(event)
        rollback = RollbackVerifier.verify(event, checkpoint_exists=False)
        comp = CompensationEngine.evaluate(event, classification, rollback)
        assert comp.constitutional_basis
        assert comp.refusal_conditions

    def test_compensation_requires_checkpoint(self):
        event = _event("dependency_unavailable")
        classification = FailureClassifier.analyze(event)
        rollback = RollbackVerifier.verify(event, checkpoint_exists=False)
        comp = CompensationEngine.evaluate(event, classification, rollback)
        assert comp.requires_checkpoint


class TestLAW03PartialRecoveryExplicit:
    """LAW-03: Invisible partial rollback is constitutional failure."""

    def test_partial_documents_irreversible_subset(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=True,
            irreversible_actions_taken=("file_deleted", "webhook_sent"),
        )
        assert r.status == RollbackStatus.PARTIAL_ONLY
        assert "file_deleted" in r.irreversible_subset
        assert "webhook_sent" in r.irreversible_subset


class TestLAW04RecoveryReplayable:
    """LAW-04: Recovery without replay is untrustworthy."""

    def test_every_execution_has_replay_data(self):
        event = _event("timeout")
        plan = RecoveryPlanner.generate(
            event, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
        )
        classification = FailureClassifier.analyze(event)
        decision = RecoveryGate.enforce(plan, classification)
        result = RecoveryExecutor.execute(decision)
        assert result.replay_data

    def test_refused_execution_has_replay_data(self):
        decision = RecoveryGate.enforce(
            RecoveryPlanner.generate(_event("timeout")),
            FailureClassifier.analyze(_event("timeout")),
            permissions_valid=False,
        )
        result = RecoveryExecutor.execute(decision)
        assert result.replay_data


class TestLAW05NoSilentResume:
    """LAW-05: Failure cannot silently resume execution."""

    def test_executor_refuses_escalate(self):
        from recovery.recovery_models import RecoveryDecision, FailureClassification
        decision = RecoveryDecision(
            verdict=RecoveryVerdict.ESCALATE,
            plan=None,
            failure=FailureClassification(
                failure_type=FailureType.TRANSIENT, severity="LOW",
                is_recoverable=True, retry_eligible=True,
                requires_escalation=True, rationale="test",
            ),
            rationale="test",
        )
        result = RecoveryExecutor.execute(decision)
        assert not result.executed

    def test_executor_refuses_block(self):
        from recovery.recovery_models import RecoveryDecision, FailureClassification
        decision = RecoveryDecision(
            verdict=RecoveryVerdict.BLOCK,
            plan=None,
            failure=FailureClassification(
                failure_type=FailureType.CONSTITUTIONAL, severity="SUPREME",
                is_recoverable=False, retry_eligible=False,
                requires_escalation=True, rationale="test",
            ),
            rationale="test",
        )
        result = RecoveryExecutor.execute(decision)
        assert not result.executed


class TestLAW06RetryIsNotRecovery:
    """LAW-06: Repeated retries without changed evidence are violations."""

    def test_exhausted_retries_escalate(self):
        c = FailureClassifier.analyze(_event("timeout", retries=5))
        assert not c.retry_eligible
        assert c.requires_escalation

    def test_retry_without_evidence_not_strategy(self):
        plan = RecoveryPlanner.generate(
            _event("timeout"), has_new_evidence=False,
        )
        assert plan.strategy != RecoveryStrategy.RETRY_WITH_EVIDENCE
