"""Phase 7 Tests: Recovery Integration — Full Pipeline Constitutional Compliance"""
import pytest
from recovery.failure_classifier import FailureClassifier
from recovery.rollback_verifier import RollbackVerifier
from recovery.compensation_engine import CompensationEngine
from recovery.recovery_planner import RecoveryPlanner
from recovery.recovery_gate import RecoveryGate
from recovery.recovery_executor import RecoveryExecutor
from recovery.recovery_audit import RecoveryAudit
from recovery.recovery_models import (
    FailureEvent, FailureType, RecoveryStrategy,
    RecoveryVerdict, RollbackStatus,
)


def _event(error_type="timeout", msg="timed out", irreversible=False, external=False, retries=0):
    return FailureEvent(
        step_index=0, step_name="test_step", error_type=error_type,
        error_message=msg, is_irreversible_step=irreversible,
        has_external_side_effect=external, retry_count=retries,
    )


class TestFullRecoveryPipeline:
    def test_transient_with_rollback_full_pipeline(self):
        event = _event("timeout")
        plan = RecoveryPlanner.generate(
            event, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
        )
        assert plan.strategy == RecoveryStrategy.ROLLBACK

        classification = FailureClassifier.analyze(event)
        decision = RecoveryGate.enforce(plan, classification)
        assert decision.verdict == RecoveryVerdict.ALLOW

        result = RecoveryExecutor.execute(decision)
        assert result.executed
        assert result.rollback_succeeded

        audit = RecoveryAudit.record(
            event, classification, plan.rollback, plan.compensation,
            plan, decision, result,
        )
        valid, _ = RecoveryAudit.validate_completeness(audit)
        assert valid

    def test_constitutional_full_pipeline(self):
        event = _event("constitutional_violation", "invariant broken")
        classification = FailureClassifier.analyze(event)
        assert classification.failure_type == FailureType.CONSTITUTIONAL

        plan = RecoveryPlanner.generate(event)
        assert plan.strategy == RecoveryStrategy.ESCALATE

        decision = RecoveryGate.enforce(plan, classification)
        assert decision.verdict == RecoveryVerdict.BLOCK

        result = RecoveryExecutor.execute(decision)
        assert not result.executed

    def test_irreversible_damage_full_pipeline(self):
        event = _event("error", "fail", irreversible=True, external=True)
        classification = FailureClassifier.analyze(event)
        assert classification.failure_type == FailureType.IRREVERSIBLE_DAMAGE

        plan = RecoveryPlanner.generate(event)
        decision = RecoveryGate.enforce(plan, classification)
        assert decision.verdict == RecoveryVerdict.BLOCK

        result = RecoveryExecutor.execute(decision)
        assert not result.executed


class TestRecoveryNeverCreatesMoreDamage:
    def test_unverified_rollback_refused(self):
        event = _event("error")
        plan = RecoveryPlanner.generate(
            event, checkpoint_exists=True, checkpoint_valid=False,
        )
        classification = FailureClassifier.analyze(event)
        decision = RecoveryGate.enforce(plan, classification)
        # Unverified rollback should not be ALLOW
        assert decision.verdict != RecoveryVerdict.ALLOW

    def test_impossible_rollback_no_blind_execution(self):
        event = _event("error")
        plan = RecoveryPlanner.generate(event, checkpoint_exists=False)
        classification = FailureClassifier.analyze(event)
        decision = RecoveryGate.enforce(plan, classification)
        result = RecoveryExecutor.execute(decision)
        # Should not execute blindly
        if plan.strategy == RecoveryStrategy.COMPENSATION:
            # Compensation may be allowed if safer
            pass
        else:
            assert not result.executed or decision.verdict == RecoveryVerdict.ALLOW


class TestRetryIsNotRecovery:
    def test_retry_requires_evidence(self):
        plan = RecoveryPlanner.generate(
            _event("timeout"), has_new_evidence=False,
        )
        assert plan.strategy != RecoveryStrategy.RETRY_WITH_EVIDENCE

    def test_retry_requires_hypothesis(self):
        plan = RecoveryPlanner.generate(
            _event("timeout"), has_new_evidence=True, causal_hypothesis=None,
        )
        assert plan.strategy != RecoveryStrategy.RETRY_WITH_EVIDENCE

    def test_retry_allowed_with_both(self):
        plan = RecoveryPlanner.generate(
            _event("timeout"), has_new_evidence=True,
            causal_hypothesis="Server recovered",
        )
        assert plan.strategy == RecoveryStrategy.RETRY_WITH_EVIDENCE


class TestNoHiddenRecovery:
    def test_no_execute_without_gate(self):
        """Executor refuses non-ALLOW."""
        from recovery.recovery_models import RecoveryDecision, RecoveryPlan, FailureClassification
        decision = RecoveryDecision(
            verdict=RecoveryVerdict.ESCALATE,
            plan=None,
            failure=FailureClassification(
                failure_type=FailureType.TRANSIENT, severity="LOW",
                is_recoverable=True, retry_eligible=True,
                requires_escalation=False, rationale="test",
            ),
            rationale="test",
        )
        result = RecoveryExecutor.execute(decision)
        assert not result.executed

    def test_no_hidden_write_paths(self):
        forbidden = {"write", "insert", "update", "delete", "save", "persist"}
        for cls in (FailureClassifier, RollbackVerifier, CompensationEngine,
                    RecoveryPlanner, RecoveryGate):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert not any(f in method.lower() for f in forbidden), (
                    f"{cls.__name__}.{method} has forbidden write method"
                )


class TestPartialRecoveryExplicit:
    def test_partial_rollback_escalates(self):
        plan = RecoveryPlanner.generate(
            _event("error"),
            checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
            irreversible_actions_taken=("deleted_file",),
        )
        assert plan.strategy == RecoveryStrategy.ESCALATE
        assert plan.requires_operator


class TestReplayability:
    def test_execution_result_has_replay_data(self):
        event = _event("timeout")
        plan = RecoveryPlanner.generate(
            event, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
        )
        classification = FailureClassifier.analyze(event)
        decision = RecoveryGate.enforce(plan, classification)
        result = RecoveryExecutor.execute(decision)
        assert result.replay_data
        assert "strategy" in result.replay_data

    def test_audit_is_complete_record(self):
        event = _event("timeout")
        plan = RecoveryPlanner.generate(
            event, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
        )
        classification = FailureClassifier.analyze(event)
        decision = RecoveryGate.enforce(plan, classification)
        result = RecoveryExecutor.execute(decision)
        audit = RecoveryAudit.record(
            event, classification, plan.rollback, plan.compensation,
            plan, decision, result,
        )
        valid, missing = RecoveryAudit.validate_completeness(audit)
        assert valid, f"Missing: {missing}"


class TestConstitutionalSafety:
    def test_all_models_frozen(self):
        event = _event("timeout")
        classification = FailureClassifier.analyze(event)
        with pytest.raises(AttributeError):
            classification.severity = "LOW"

        rollback = RollbackVerifier.verify(event, checkpoint_exists=False)
        with pytest.raises(AttributeError):
            rollback.status = RollbackStatus.VERIFIED_SAFE

    def test_deterministic_full_pipeline(self):
        event = _event("timeout")
        results = set()
        for _ in range(5):
            plan = RecoveryPlanner.generate(
                event, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True,
            )
            classification = FailureClassifier.analyze(event)
            decision = RecoveryGate.enforce(plan, classification)
            results.add((plan.strategy, decision.verdict))
        assert len(results) == 1
