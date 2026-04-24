"""
Ciel — Safety Simulator (Phase 5)

Mandatory failure simulation before irreversible execution.
Answers: "If this is wrong, what breaks?"

Simulation skipping is forbidden.
"""

from __future__ import annotations

from autonomy.decision_models import (
    ActionClassification,
    RiskClass,
    SafetySimulationResult,
)
from autonomy.thresholds import (
    MODERATE_BLAST_RADIUS_THRESHOLD,
    WIDE_BLAST_RADIUS_THRESHOLD,
)


class SafetySimulator:
    """Pre-execution failure simulation.

    Required for all irreversible and destructive actions.
    Pure. Deterministic. No IO.
    """

    @staticmethod
    def simulate(
        classification: ActionClassification,
        affected_item_count: int = 1,
        has_backup: bool = False,
        has_contradictions: bool = False,
        memory_age_days: float = 0.0,
        dependency_count: int = 0,
    ) -> SafetySimulationResult:
        """Simulate failure scenario for a proposed action.

        Parameters:
            classification: Action risk classification.
            affected_item_count: Number of items affected by action.
            has_backup: Whether a backup/snapshot exists.
            has_contradictions: Whether contradicting memories exist.
            memory_age_days: Age of memory informing this decision.
            dependency_count: Number of downstream dependencies.

        Returns:
            SafetySimulationResult with proceed/escalate/refuse decision.
        """
        blast_radius = affected_item_count

        # Rollback analysis
        if RiskClass.DESTRUCTIVE in classification.risk_classes:
            rollback_exists = has_backup
            rollback_cost = "low" if has_backup else "impossible"
        elif classification.is_irreversible:
            rollback_exists = has_backup
            rollback_cost = "moderate" if has_backup else "high"
        else:
            rollback_exists = True
            rollback_cost = "low"

        # Dependency risk
        if dependency_count == 0:
            dependency_risk = "none"
        elif dependency_count <= 3:
            dependency_risk = "low"
        elif dependency_count <= 10:
            dependency_risk = "moderate"
        else:
            dependency_risk = "high"

        # Stale memory risk
        stale_memory_risk = memory_age_days > 7.0

        # Contradiction risk
        contradiction_risk = has_contradictions

        # Decision logic
        wide_blast = blast_radius > WIDE_BLAST_RADIUS_THRESHOLD
        moderate_blast = blast_radius > MODERATE_BLAST_RADIUS_THRESHOLD

        # Wide blast + no rollback = automatic refusal
        if wide_blast and not rollback_exists:
            return SafetySimulationResult(
                blast_radius=blast_radius,
                rollback_exists=rollback_exists,
                rollback_cost=rollback_cost,
                dependency_risk=dependency_risk,
                stale_memory_risk=stale_memory_risk,
                contradiction_risk=contradiction_risk,
                safe_to_proceed=False,
                requires_escalation=True,
                rationale=(
                    f"REFUSE: Blast radius ({blast_radius}) exceeds threshold "
                    f"({WIDE_BLAST_RADIUS_THRESHOLD}) with no rollback path. "
                    f"Autonomous execution forbidden."
                ),
            )

        # Contradiction + irreversible = escalation
        if contradiction_risk and classification.is_irreversible:
            return SafetySimulationResult(
                blast_radius=blast_radius,
                rollback_exists=rollback_exists,
                rollback_cost=rollback_cost,
                dependency_risk=dependency_risk,
                stale_memory_risk=stale_memory_risk,
                contradiction_risk=contradiction_risk,
                safe_to_proceed=False,
                requires_escalation=True,
                rationale=(
                    "ESCALATE: Contradicting memories detected for irreversible action. "
                    "Operator review required before proceeding."
                ),
            )

        # Stale memory + destructive = escalation
        if stale_memory_risk and RiskClass.DESTRUCTIVE in classification.risk_classes:
            return SafetySimulationResult(
                blast_radius=blast_radius,
                rollback_exists=rollback_exists,
                rollback_cost=rollback_cost,
                dependency_risk=dependency_risk,
                stale_memory_risk=stale_memory_risk,
                contradiction_risk=contradiction_risk,
                safe_to_proceed=False,
                requires_escalation=True,
                rationale=(
                    f"ESCALATE: Stale memory ({memory_age_days:.1f} days) "
                    f"informing destructive action. Evidence may be outdated."
                ),
            )

        # Moderate blast without backup = escalation
        if moderate_blast and not rollback_exists:
            return SafetySimulationResult(
                blast_radius=blast_radius,
                rollback_exists=rollback_exists,
                rollback_cost=rollback_cost,
                dependency_risk=dependency_risk,
                stale_memory_risk=stale_memory_risk,
                contradiction_risk=contradiction_risk,
                safe_to_proceed=False,
                requires_escalation=True,
                rationale=(
                    f"ESCALATE: Moderate blast radius ({blast_radius}) without rollback. "
                    f"Operator visibility required."
                ),
            )

        # Safe to proceed
        rationale_parts = [f"Simulation passed. Blast radius: {blast_radius}."]
        if rollback_exists:
            rationale_parts.append(f"Rollback available (cost: {rollback_cost}).")
        if dependency_risk != "none":
            rationale_parts.append(f"Dependency risk: {dependency_risk}.")

        return SafetySimulationResult(
            blast_radius=blast_radius,
            rollback_exists=rollback_exists,
            rollback_cost=rollback_cost,
            dependency_risk=dependency_risk,
            stale_memory_risk=stale_memory_risk,
            contradiction_risk=contradiction_risk,
            safe_to_proceed=True,
            requires_escalation=False,
            rationale=" ".join(rationale_parts),
        )
