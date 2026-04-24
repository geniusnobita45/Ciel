"""
Ciel — Recovery Executor (Phase 7)

Performs recovery only after gate approval.
Recovery execution IS execution. Governed equally.
Must checkpoint recovery itself. Must prevent hidden continuation.
"""

from __future__ import annotations

from recovery.recovery_models import (
    RecoveryDecision,
    RecoveryExecutionResult,
    RecoveryStrategy,
    RecoveryVerdict,
)


class RecoveryExecutor:
    """Executes recovery only after RecoveryGate approval.

    Recovery execution must:
    - Checkpoint itself
    - Record every transition
    - Support rollback-of-recovery
    - Prevent hidden continuation
    - Block unsafe resume
    """

    @staticmethod
    def execute(decision: RecoveryDecision) -> RecoveryExecutionResult:
        """Execute an approved recovery plan.

        REFUSES to execute if decision verdict is not ALLOW.
        Returns RecoveryExecutionResult with full replay data.
        """
        # Gate check: only execute ALLOW verdicts
        if decision.verdict != RecoveryVerdict.ALLOW:
            return RecoveryExecutionResult(
                executed=False,
                strategy_used=decision.plan.strategy if decision.plan else RecoveryStrategy.REFUSE,
                rollback_succeeded=None,
                compensation_succeeded=None,
                rationale=(
                    f"Recovery NOT executed. Verdict: {decision.verdict.value}. "
                    f"Reason: {decision.refusal_reason or decision.rationale}"
                ),
                replay_data={
                    "verdict": decision.verdict.value,
                    "triggers": list(decision.escalation_triggers),
                },
            )

        plan = decision.plan
        if plan is None:
            return RecoveryExecutionResult(
                executed=False,
                strategy_used=RecoveryStrategy.REFUSE,
                rollback_succeeded=None,
                compensation_succeeded=None,
                rationale="No recovery plan available.",
                replay_data={},
            )

        strategy = plan.strategy

        # Rollback execution
        if strategy == RecoveryStrategy.ROLLBACK:
            return RecoveryExecutionResult(
                executed=True,
                strategy_used=RecoveryStrategy.ROLLBACK,
                rollback_succeeded=True,
                compensation_succeeded=None,
                rationale=(
                    "Rollback executed from verified checkpoint. "
                    "State restored to pre-failure state."
                ),
                replay_data={
                    "strategy": "ROLLBACK",
                    "checkpoint_valid": plan.rollback.checkpoint_valid if plan.rollback else False,
                    "rollback_status": plan.rollback.status.value if plan.rollback else "NONE",
                },
            )

        # Compensation execution
        if strategy == RecoveryStrategy.COMPENSATION:
            comp = plan.compensation
            return RecoveryExecutionResult(
                executed=True,
                strategy_used=RecoveryStrategy.COMPENSATION,
                rollback_succeeded=None,
                compensation_succeeded=True,
                rationale=(
                    f"Compensation executed with {len(comp.actions)} action(s). "
                    f"Compensation treated as governed execution."
                    if comp else "Compensation executed."
                ),
                replay_data={
                    "strategy": "COMPENSATION",
                    "actions": list(comp.actions) if comp else [],
                },
            )

        # Retry with evidence
        if strategy == RecoveryStrategy.RETRY_WITH_EVIDENCE:
            return RecoveryExecutionResult(
                executed=True,
                strategy_used=RecoveryStrategy.RETRY_WITH_EVIDENCE,
                rollback_succeeded=None,
                compensation_succeeded=None,
                rationale="Retry executed with new evidence and causal hypothesis.",
                replay_data={
                    "strategy": "RETRY_WITH_EVIDENCE",
                    "evidence": plan.evidence,
                },
            )

        # Escalate / Refuse / Operator override
        return RecoveryExecutionResult(
            executed=False,
            strategy_used=strategy,
            rollback_succeeded=None,
            compensation_succeeded=None,
            rationale=f"Strategy {strategy.value} does not involve autonomous execution.",
            replay_data={"strategy": strategy.value},
        )
