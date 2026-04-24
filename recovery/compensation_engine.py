"""
Ciel — Compensation Engine (Phase 7)

LAW-02: Compensation is new execution.
Compensation must pass full constitutional validation.
No "quick fix" logic. No governance bypass.
"""

from __future__ import annotations

from recovery.recovery_models import (
    CompensationPlan,
    FailureClassification,
    FailureEvent,
    FailureType,
    RollbackAssessment,
    RollbackStatus,
)


# Compensation strategies by failure type
_COMPENSATION_MAP: dict[FailureType, tuple[str, ...]] = {
    FailureType.TRANSIENT: ("retry_with_backoff",),
    FailureType.PERMISSION: ("request_permission_grant",),
    FailureType.STATE_DIVERGENCE: ("reconcile_state", "restore_from_checkpoint"),
    FailureType.DEPENDENCY: ("wait_for_dependency", "use_fallback_dependency"),
    FailureType.CONTRADICTION: ("surface_contradiction", "escalate_to_operator"),
    FailureType.IRREVERSIBLE_DAMAGE: ("escalate_to_operator",),
    FailureType.CONSTITUTIONAL: ("escalate_to_operator",),
    FailureType.ROLLBACK_FAILURE: ("escalate_to_operator",),
}


class CompensationEngine:
    """Validates whether compensating action is safer than rollback.

    LAW-02: Compensation is a full governed execution.
    Not an exception path. Not a quick fix.
    """

    @staticmethod
    def evaluate(
        event: FailureEvent,
        classification: FailureClassification,
        rollback: RollbackAssessment,
    ) -> CompensationPlan:
        """Evaluate compensation viability.

        Returns CompensationPlan — may recommend escalation if compensation
        is not demonstrably safer than the alternatives.
        """
        actions = _COMPENSATION_MAP.get(
            classification.failure_type,
            ("escalate_to_operator",),
        )

        # Irreversible damage — compensation cannot fix what's already destroyed
        if classification.failure_type == FailureType.IRREVERSIBLE_DAMAGE:
            return CompensationPlan(
                actions=("escalate_to_operator",),
                requires_permission=True,
                requires_checkpoint=False,
                requires_simulation=False,
                safer_than_rollback=False,
                blast_radius=0,
                rationale=(
                    "Irreversible damage. Compensation cannot undo destruction. "
                    "Operator intervention mandatory."
                ),
                constitutional_basis="EXECUTION_DOCTRINE §5: Rollback outranks completion.",
                refusal_conditions=(
                    "Compensation forbidden for irreversible damage without operator",
                ),
            )

        # Constitutional failure — no autonomous compensation
        if classification.failure_type == FailureType.CONSTITUTIONAL:
            return CompensationPlan(
                actions=("escalate_to_operator",),
                requires_permission=True,
                requires_checkpoint=False,
                requires_simulation=False,
                safer_than_rollback=False,
                blast_radius=0,
                rationale="Constitutional failure. No autonomous compensation allowed.",
                constitutional_basis="SYSTEM_CONSTITUTION: Constitutional failures require operator review.",
                refusal_conditions=("Autonomous compensation forbidden for constitutional failures",),
            )

        # If rollback is verified safe, prefer rollback over compensation
        if rollback.status == RollbackStatus.VERIFIED_SAFE:
            return CompensationPlan(
                actions=actions,
                requires_permission=classification.failure_type != FailureType.TRANSIENT,
                requires_checkpoint=True,
                requires_simulation=event.is_irreversible_step,
                safer_than_rollback=False,
                blast_radius=1,
                rationale=(
                    "Verified rollback available. Rollback is safer than compensation. "
                    "Compensation available as alternative but not recommended."
                ),
                constitutional_basis="EXECUTION_DOCTRINE §5: Rollback outranks forward progress.",
                refusal_conditions=(
                    "Prefer rollback when verified safe",
                    "Compensation only if rollback fails",
                ),
            )

        # Rollback unavailable or partial — compensation may be necessary
        requires_perm = classification.failure_type not in (
            FailureType.TRANSIENT, FailureType.DEPENDENCY,
        )
        requires_sim = event.is_irreversible_step or event.has_external_side_effect

        return CompensationPlan(
            actions=actions,
            requires_permission=requires_perm,
            requires_checkpoint=True,
            requires_simulation=requires_sim,
            safer_than_rollback=rollback.status in (RollbackStatus.IMPOSSIBLE, RollbackStatus.UNVERIFIED),
            blast_radius=max(1, rollback.blast_radius),
            rationale=(
                f"Rollback status: {rollback.status.value}. "
                f"Compensation with {len(actions)} action(s) proposed. "
                f"{'Safer than rollback.' if rollback.status in (RollbackStatus.IMPOSSIBLE, RollbackStatus.UNVERIFIED) else 'Rollback preferred.'}"
            ),
            constitutional_basis="Phase 7 LAW-02: Compensation is new execution with full validation.",
            refusal_conditions=(
                "Compensation must pass permission validation",
                "Compensation must create its own checkpoint",
                "Compensation must pass failure simulation if irreversible",
            ),
        )
