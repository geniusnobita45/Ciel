"""
Ciel — Recovery Audit (Phase 7)

Permanent audit system for recovery.
Recovery audit must be stronger than execution audit.
Post-failure truth is harder to preserve.
"""

from __future__ import annotations

from recovery.recovery_models import (
    CompensationPlan,
    FailureClassification,
    FailureEvent,
    RecoveryAuditRecord,
    RecoveryDecision,
    RecoveryExecutionResult,
    RecoveryPlan,
    RollbackAssessment,
)


class RecoveryAudit:
    """Permanent audit system for recovery operations.

    Every recovery must produce a complete audit record:
    - Original failure
    - Classification rationale
    - Rollback assessment
    - Compensation evaluation
    - Recovery plan selection
    - Gate decision
    - Execution result
    - Operator overrides

    No hidden recovery. No unaudited mutation.
    """

    @staticmethod
    def record(
        event: FailureEvent,
        classification: FailureClassification,
        rollback: RollbackAssessment | None,
        compensation: CompensationPlan | None,
        plan: RecoveryPlan,
        decision: RecoveryDecision,
        execution_result: RecoveryExecutionResult | None = None,
        operator_override: bool = False,
        override_reason: str | None = None,
    ) -> RecoveryAuditRecord:
        """Create a permanent recovery audit record.

        Returns RecoveryAuditRecord — frozen, complete, replayable.
        """
        return RecoveryAuditRecord(
            failure_event=event,
            classification=classification,
            rollback_assessment=rollback,
            compensation_plan=compensation,
            recovery_plan=plan,
            decision=decision,
            execution_result=execution_result,
            operator_override=operator_override,
            override_reason=override_reason,
            rationale=(
                f"Audit: {classification.failure_type.value} → "
                f"{plan.strategy.value} → {decision.verdict.value}"
                f"{' → EXECUTED' if execution_result and execution_result.executed else ' → NOT EXECUTED'}"
                f"{' [OPERATOR OVERRIDE]' if operator_override else ''}"
            ),
        )

    @staticmethod
    def validate_completeness(audit: RecoveryAuditRecord) -> tuple[bool, list[str]]:
        """Validate that an audit record is complete.

        Returns (is_complete, missing_fields).
        """
        missing: list[str] = []

        if audit.failure_event is None:
            missing.append("failure_event")
        if audit.classification is None:
            missing.append("classification")
        if audit.recovery_plan is None:
            missing.append("recovery_plan")
        if audit.decision is None:
            missing.append("decision")
        if not audit.rationale:
            missing.append("rationale")
        if audit.operator_override and not audit.override_reason:
            missing.append("override_reason (operator override without reason)")

        return len(missing) == 0, missing
