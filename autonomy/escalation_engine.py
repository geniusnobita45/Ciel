"""
Ciel — Escalation Engine (Phase 5)

Mandatory escalation routing. Enforces AUTONOMY_DOCTRINE Section 5.
Escalation is success. Guessing is failure.
"""

from __future__ import annotations

from autonomy.decision_models import (
    ActionClassification,
    EscalationDecision,
    RiskClass,
    SafetySimulationResult,
    UncertaintyLevel,
)
from autonomy.thresholds import (
    CONTRADICTION_ESCALATION_COUNT,
    ESCALATION_CONFIDENCE_FLOOR,
)


class EscalationEngine:
    """Mandatory escalation routing.

    When ANY trigger fires, escalation is mandatory.
    Triggers are structural, not negotiable.
    """

    @staticmethod
    def evaluate(
        classification: ActionClassification,
        confidence: float,
        uncertainty: UncertaintyLevel,
        contradiction_count: int = 0,
        recovery_path_clear: bool = True,
        permissions_certain: bool = True,
        retry_budget_exhausted: bool = False,
        operator_requested_review: bool = False,
        simulation: SafetySimulationResult | None = None,
    ) -> EscalationDecision:
        """Evaluate whether escalation is required.

        Checks all mandatory triggers from AUTONOMY_DOCTRINE Section 5.
        ANY trigger = mandatory escalation. No override.
        """
        triggers: list[str] = []

        # 1. Insufficient confidence
        if confidence < ESCALATION_CONFIDENCE_FLOOR:
            triggers.append(
                f"insufficient_confidence ({confidence:.2f} < {ESCALATION_CONFIDENCE_FLOOR})"
            )

        # 2. Contradictory evidence
        if contradiction_count >= CONTRADICTION_ESCALATION_COUNT:
            triggers.append(
                f"contradictory_evidence ({contradiction_count} contradictions)"
            )

        # 3. Unclear recovery path
        if not recovery_path_clear:
            triggers.append("unclear_recovery_path")

        # 4. Destructive action
        if RiskClass.DESTRUCTIVE in classification.risk_classes:
            triggers.append("destructive_action")

        # 5. Uncertain permissions
        if not permissions_certain:
            triggers.append("uncertain_permissions")

        # 6. Retry budget exhausted
        if retry_budget_exhausted:
            triggers.append("retry_budget_exhausted")

        # 7. Operator requested review
        if operator_requested_review:
            triggers.append("operator_requested_review")

        # 8. Irreversible + uncertain/ambiguous/unknown
        if classification.is_irreversible and uncertainty in (
            UncertaintyLevel.UNCERTAIN,
            UncertaintyLevel.AMBIGUOUS,
            UncertaintyLevel.UNKNOWN,
        ):
            triggers.append(
                f"irreversible_under_{uncertainty.value.lower()}"
            )

        # 9. Simulation requires escalation
        if simulation is not None and simulation.requires_escalation:
            triggers.append("simulation_requires_escalation")

        if not triggers:
            return EscalationDecision(
                must_escalate=False,
                triggered_by=(),
                severity="LOW",
                rationale="No escalation triggers fired. Autonomous execution permitted.",
            )

        # Determine severity from trigger types
        severity = _compute_severity(triggers, classification)

        return EscalationDecision(
            must_escalate=True,
            triggered_by=tuple(triggers),
            severity=severity,
            rationale=(
                f"ESCALATION MANDATORY. {len(triggers)} trigger(s) fired: "
                f"{', '.join(triggers)}. Autonomous execution suspended."
            ),
        )


def _compute_severity(
    triggers: list[str],
    classification: ActionClassification,
) -> str:
    """Compute escalation severity from triggers."""
    if any("destructive" in t for t in triggers):
        return "SUPREME"
    if any("irreversible" in t for t in triggers):
        return "CRITICAL"
    if any("contradictory" in t for t in triggers):
        return "CRITICAL"
    if any("unclear_recovery" in t for t in triggers):
        return "HIGH"
    if len(triggers) >= 3:
        return "HIGH"
    return "MEDIUM"
