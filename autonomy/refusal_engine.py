"""
Ciel — Refusal Engine (Phase 5)

Autonomous refusal when execution violates constitutional law.
Refusal is success. Unsafe execution is failure.
AUTONOMY_DOCTRINE Section 10.
"""

from __future__ import annotations

from autonomy.decision_models import (
    ActionClassification,
    EscalationDecision,
    PermissionDecision,
    RefusalDecision,
    SafetySimulationResult,
    UncertaintyLevel,
)
from autonomy.thresholds import ESCALATION_CONFIDENCE_FLOOR


class RefusalEngine:
    """Autonomous refusal engine.

    Refusal is a valid autonomous decision.
    It is not a failure mode.
    """

    @staticmethod
    def evaluate(
        classification: ActionClassification,
        confidence: float,
        uncertainty: UncertaintyLevel,
        permission: PermissionDecision | None = None,
        simulation: SafetySimulationResult | None = None,
        recovery_path_clear: bool = True,
    ) -> RefusalDecision:
        """Evaluate whether execution must be refused.

        Checks RF-01 through RF-05 from AUTONOMY_DOCTRINE Section 10.
        """

        # RF-01: Unsafe ambiguity — irreversible + uncertain/ambiguous/unknown
        if classification.is_irreversible and uncertainty in (
            UncertaintyLevel.UNCERTAIN,
            UncertaintyLevel.AMBIGUOUS,
            UncertaintyLevel.UNKNOWN,
        ):
            return RefusalDecision(
                must_refuse=True,
                reason="Unsafe ambiguity on irreversible action.",
                refusal_code="RF-01",
                required_evidence="Confidence must reach CERTAIN or CONFIDENT before proceeding.",
                alternative_actions=(
                    "Gather additional evidence",
                    "Request operator approval",
                    "Downgrade to reversible alternative",
                ),
                rationale=(
                    f"Irreversible action under {uncertainty.value} uncertainty. "
                    f"AUTONOMY_DOCTRINE RF-01 mandates refusal."
                ),
            )

        # RF-02: Missing permissions
        if permission is not None and not permission.granted:
            return RefusalDecision(
                must_refuse=True,
                reason=f"Permission denied: {permission.denied_reason}",
                refusal_code="RF-02",
                required_evidence=f"Permission scope '{permission.required_scope}' must be granted.",
                alternative_actions=(
                    "Request operator to grant permission",
                    "Choose alternative action within granted scope",
                ),
                rationale=(
                    f"Permission denied for scope '{permission.required_scope}'. "
                    f"AUTONOMY_DOCTRINE RF-02 mandates refusal."
                ),
            )

        # RF-03: Insufficient confidence
        if confidence < classification.min_confidence:
            return RefusalDecision(
                must_refuse=True,
                reason=(
                    f"Confidence {confidence:.2f} below threshold "
                    f"{classification.min_confidence:.2f} for {classification.action_type}."
                ),
                refusal_code="RF-03",
                required_evidence=(
                    f"Confidence must reach {classification.min_confidence:.2f} "
                    f"for this risk class."
                ),
                alternative_actions=(
                    "Gather fresher evidence",
                    "Request operator override",
                ),
                rationale=(
                    f"Confidence {confidence:.2f} insufficient for "
                    f"{', '.join(rc.value for rc in classification.risk_classes)}. "
                    f"AUTONOMY_DOCTRINE RF-03 mandates refusal."
                ),
            )

        # RF-04: Unclear recovery path
        if not recovery_path_clear and classification.is_irreversible:
            return RefusalDecision(
                must_refuse=True,
                reason="No clear recovery path for irreversible action.",
                refusal_code="RF-04",
                required_evidence="Recovery path must be identified before execution.",
                alternative_actions=(
                    "Create backup before executing",
                    "Request operator to define rollback strategy",
                ),
                rationale=(
                    "Irreversible action without recovery path. "
                    "AUTONOMY_DOCTRINE RF-04 mandates refusal."
                ),
            )

        # RF-05: Simulation failed
        if simulation is not None and not simulation.safe_to_proceed:
            return RefusalDecision(
                must_refuse=True,
                reason=f"Safety simulation failed: {simulation.rationale}",
                refusal_code="RF-05",
                required_evidence="Simulation must pass before execution.",
                alternative_actions=(
                    "Reduce blast radius",
                    "Create backup/rollback path",
                    "Request operator approval",
                ),
                rationale=(
                    f"Safety simulation rejected execution. "
                    f"Blast radius: {simulation.blast_radius}, "
                    f"Rollback: {simulation.rollback_exists}."
                ),
            )

        # No refusal needed
        return RefusalDecision(
            must_refuse=False,
            reason="All refusal checks passed.",
            refusal_code="NONE",
            required_evidence="N/A",
            alternative_actions=(),
            rationale="No refusal conditions triggered. Execution may proceed.",
        )
