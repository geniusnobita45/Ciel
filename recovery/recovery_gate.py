"""
Ciel — Recovery Gate (Phase 7)

Supreme enforcement layer for recovery decisions.
ALLOW | REFUSE | ESCALATE | BLOCK.
No optimization layer may override. Only operator authority.
"""

from __future__ import annotations

from recovery.recovery_models import (
    FailureClassification,
    FailureType,
    RecoveryDecision,
    RecoveryPlan,
    RecoveryStrategy,
    RecoveryVerdict,
    RollbackStatus,
)


class RecoveryGate:
    """Supreme enforcement gate for recovery.

    Mandatory refusal triggers:
    - rollback impossible
    - invalid checkpoint
    - unsafe compensation
    - constitutional conflict
    - irreversible damage without safe containment
    - contradictory recovery state
    - unsafe resume
    - permission revocation
    - operator-required path without approval
    """

    @staticmethod
    def enforce(
        plan: RecoveryPlan,
        classification: FailureClassification,
        operator_approved: bool = False,
        permissions_valid: bool = True,
        state_verified: bool = True,
        contradiction_free: bool = True,
    ) -> RecoveryDecision:
        """Enforce constitutional recovery decision.

        Returns RecoveryDecision with verdict and full rationale.
        """
        triggers: list[str] = []

        # 1. Constitutional failure without operator
        if classification.failure_type == FailureType.CONSTITUTIONAL and not operator_approved:
            triggers.append("constitutional_failure_no_operator")

        # 2. Irreversible damage without operator
        if classification.failure_type == FailureType.IRREVERSIBLE_DAMAGE and not operator_approved:
            triggers.append("irreversible_damage_no_operator")

        # 3. Rollback impossible and compensation unsafe
        if (plan.rollback and plan.rollback.status == RollbackStatus.IMPOSSIBLE
                and plan.strategy == RecoveryStrategy.COMPENSATION
                and plan.compensation and not plan.compensation.safer_than_rollback):
            triggers.append("no_safe_recovery_path")

        # 4. Operator required but not approved
        if plan.requires_operator and not operator_approved:
            triggers.append("operator_required_not_approved")

        # 5. Permissions revoked
        if not permissions_valid:
            triggers.append("permissions_revoked")

        # 6. State not verified (unsafe resume)
        if not state_verified:
            triggers.append("state_unverified_unsafe_resume")

        # 7. Contradictory recovery state
        if not contradiction_free:
            triggers.append("contradictory_recovery_state")

        # 8. Invalid checkpoint for rollback
        if (plan.strategy == RecoveryStrategy.ROLLBACK
                and plan.rollback
                and not plan.rollback.checkpoint_valid):
            triggers.append("invalid_checkpoint_for_rollback")

        # 9. Unverified rollback used as strategy
        if (plan.strategy == RecoveryStrategy.ROLLBACK
                and plan.rollback
                and plan.rollback.status == RollbackStatus.UNVERIFIED):
            triggers.append("unverified_rollback_used")

        # Decision
        if not triggers:
            return RecoveryDecision(
                verdict=RecoveryVerdict.ALLOW,
                plan=plan,
                failure=classification,
                rationale="All recovery checks passed. Recovery authorized.",
                constitutional_basis="Recovery plan verified safe.",
            )

        # Determine verdict severity
        block_triggers = {
            "constitutional_failure_no_operator",
            "irreversible_damage_no_operator",
            "no_safe_recovery_path",
        }
        refuse_triggers = {
            "invalid_checkpoint_for_rollback",
            "unverified_rollback_used",
            "permissions_revoked",
        }

        if any(t in block_triggers for t in triggers):
            return RecoveryDecision(
                verdict=RecoveryVerdict.BLOCK,
                plan=plan,
                failure=classification,
                refusal_reason=f"BLOCKED: {', '.join(triggers)}",
                escalation_triggers=tuple(triggers),
                rationale=(
                    f"Recovery BLOCKED. {len(triggers)} trigger(s): "
                    f"{', '.join(triggers)}. Autonomous recovery forbidden."
                ),
                constitutional_basis="EXECUTION_DOCTRINE §11: Refusing unsafe execution is successful governance.",
            )

        if any(t in refuse_triggers for t in triggers):
            return RecoveryDecision(
                verdict=RecoveryVerdict.REFUSE,
                plan=plan,
                failure=classification,
                refusal_reason=f"REFUSED: {', '.join(triggers)}",
                escalation_triggers=tuple(triggers),
                rationale=(
                    f"Recovery REFUSED. {len(triggers)} trigger(s): "
                    f"{', '.join(triggers)}."
                ),
                constitutional_basis="Phase 7 LAW-01: Unverified rollback = no rollback.",
            )

        return RecoveryDecision(
            verdict=RecoveryVerdict.ESCALATE,
            plan=plan,
            failure=classification,
            escalation_triggers=tuple(triggers),
            rationale=(
                f"Recovery requires ESCALATION. {len(triggers)} trigger(s): "
                f"{', '.join(triggers)}."
            ),
            constitutional_basis="AUTONOMY_DOCTRINE §5: Escalation is success.",
        )
