"""
Ciel — Recovery Planner (Phase 7)

Generates constitutional recovery strategy.
Chooses safest recoverable path. Never fastest. Never most convenient.
"""

from __future__ import annotations

from recovery.recovery_models import (
    CompensationPlan,
    FailureClassification,
    FailureEvent,
    FailureType,
    RecoveryPlan,
    RecoveryStrategy,
    RollbackAssessment,
    RollbackStatus,
)
from recovery.failure_classifier import FailureClassifier
from recovery.rollback_verifier import RollbackVerifier
from recovery.compensation_engine import CompensationEngine


class RecoveryPlanner:
    """Generates constitutional recovery strategy.

    Always chooses the safest path. Safety is determined by:
    1. Recoverability of the recovery action itself
    2. Blast radius of recovery
    3. Verifiability of the outcome
    """

    @staticmethod
    def generate(
        event: FailureEvent,
        checkpoint_exists: bool = False,
        checkpoint_valid: bool = False,
        restoration_tested: bool = False,
        dependencies_available: bool = True,
        irreversible_actions_taken: tuple[str, ...] = (),
        has_new_evidence: bool = False,
        causal_hypothesis: str | None = None,
    ) -> RecoveryPlan:
        """Generate a recovery plan for a failure event.

        Returns RecoveryPlan with strategy, assessments, and rationale.
        """
        # Step 1: Classify failure
        classification = FailureClassifier.analyze(event)

        # Step 2: Verify rollback
        rollback = RollbackVerifier.verify(
            event,
            checkpoint_exists=checkpoint_exists,
            checkpoint_valid=checkpoint_valid,
            restoration_tested=restoration_tested,
            dependencies_available=dependencies_available,
            irreversible_actions_taken=irreversible_actions_taken,
        )

        # Step 3: Evaluate compensation
        compensation = CompensationEngine.evaluate(event, classification, rollback)

        # Step 4: Select safest strategy
        return _select_strategy(
            event, classification, rollback, compensation,
            has_new_evidence, causal_hypothesis,
        )


def _select_strategy(
    event: FailureEvent,
    classification: FailureClassification,
    rollback: RollbackAssessment,
    compensation: CompensationPlan,
    has_new_evidence: bool,
    causal_hypothesis: str | None,
) -> RecoveryPlan:
    """Select the safest recovery strategy."""

    # Constitutional failure → always escalate
    if classification.failure_type == FailureType.CONSTITUTIONAL:
        return RecoveryPlan(
            strategy=RecoveryStrategy.ESCALATE,
            rollback=rollback,
            compensation=None,
            requires_operator=True,
            rationale="Constitutional failure. Autonomous recovery forbidden.",
            constitutional_basis="SYSTEM_CONSTITUTION: Constitutional violations require operator review.",
        )

    # Irreversible damage → always escalate
    if classification.failure_type == FailureType.IRREVERSIBLE_DAMAGE:
        return RecoveryPlan(
            strategy=RecoveryStrategy.ESCALATE,
            rollback=rollback,
            compensation=None,
            requires_operator=True,
            rationale="Irreversible damage detected. Operator intervention mandatory.",
            constitutional_basis="EXECUTION_DOCTRINE §5: Rollback outranks completion.",
        )

    # Verified rollback available → prefer rollback
    if rollback.status == RollbackStatus.VERIFIED_SAFE:
        return RecoveryPlan(
            strategy=RecoveryStrategy.ROLLBACK,
            rollback=rollback,
            compensation=compensation,
            requires_operator=False,
            rationale="Verified rollback available. Safest recovery path.",
            constitutional_basis="EXECUTION_DOCTRINE §5: Rollback verified and safe.",
        )

    # Transient failure with new evidence → retry eligible
    if (classification.failure_type == FailureType.TRANSIENT
            and classification.retry_eligible
            and has_new_evidence
            and causal_hypothesis):
        return RecoveryPlan(
            strategy=RecoveryStrategy.RETRY_WITH_EVIDENCE,
            rollback=rollback,
            compensation=None,
            requires_operator=False,
            rationale=(
                f"Transient failure with new evidence. "
                f"Causal hypothesis: {causal_hypothesis}. "
                f"Retry permitted under LAW-06."
            ),
            evidence={"hypothesis": causal_hypothesis, "new_evidence": True},
            constitutional_basis="Phase 7 LAW-06: Retry requires new evidence and causal hypothesis.",
        )

    # Transient without evidence → escalate, not retry
    if classification.failure_type == FailureType.TRANSIENT and not has_new_evidence:
        return RecoveryPlan(
            strategy=RecoveryStrategy.ESCALATE,
            rollback=rollback,
            compensation=None,
            requires_operator=False,
            rationale=(
                "Transient failure but no new evidence. "
                "Retrying the same unknown is not intelligence. Escalate."
            ),
            constitutional_basis="Phase 7 LAW-06: Retry without new evidence is forbidden.",
        )

    # Partial rollback → escalate with documentation
    if rollback.status == RollbackStatus.PARTIAL_ONLY:
        return RecoveryPlan(
            strategy=RecoveryStrategy.ESCALATE,
            rollback=rollback,
            compensation=compensation,
            requires_operator=True,
            rationale=(
                f"Only partial rollback available. "
                f"Irreversible subset: {', '.join(rollback.irreversible_subset)}. "
                f"Operator must approve partial recovery."
            ),
            constitutional_basis="Phase 7 LAW-03: Partial recovery must be explicit.",
        )

    # Compensation safer than rollback and validated
    if compensation.safer_than_rollback:
        return RecoveryPlan(
            strategy=RecoveryStrategy.COMPENSATION,
            rollback=rollback,
            compensation=compensation,
            requires_operator=compensation.requires_permission,
            rationale=(
                f"Rollback {rollback.status.value}. "
                f"Compensation with {len(compensation.actions)} action(s) is safer."
            ),
            constitutional_basis="Phase 7 LAW-02: Compensation is new governed execution.",
        )

    # Default: refuse autonomous recovery
    return RecoveryPlan(
        strategy=RecoveryStrategy.REFUSE,
        rollback=rollback,
        compensation=compensation,
        requires_operator=True,
        rationale=(
            f"No safe autonomous recovery path. "
            f"Rollback: {rollback.status.value}. "
            f"Classification: {classification.failure_type.value}. "
            f"Refusing to prevent recovery damage exceeding original failure."
        ),
        constitutional_basis="Phase 7: Recovery may never create more damage than the original failure.",
    )
