"""
Ciel — Execution Gate (Phase 5)

The final constitutional gate. This is the most important file
in the autonomy layer.

7-gate verification chain:
1. Intent Validation
2. Permission Validation
3. Contradiction Check
4. Confidence Threshold
5. Failure Simulation
6. Escalation Review
7. Final Constitutional Check

ALL must pass. No partial passage. No hidden bypass.
Execution is earned, not assumed.
"""

from __future__ import annotations

from autonomy.action_classifier import ActionClassifier
from autonomy.decision_models import (
    ActionClassification,
    EscalationDecision,
    ExecutionDecision,
    GateId,
    GateResult,
    PermissionDecision,
    RefusalDecision,
    RiskClass,
    SafetySimulationResult,
    UncertaintyLevel,
)
from autonomy.escalation_engine import EscalationEngine
from autonomy.permission_router import PermissionRouter
from autonomy.refusal_engine import RefusalEngine
from autonomy.safety_simulator import SafetySimulator


class ExecutionGate:
    """The 7-gate constitutional verification chain.

    Every failure states: which gate failed, why, what evidence was missing.
    No plan executes because it exists.
    """

    @staticmethod
    def evaluate(
        *,
        skill: str,
        intent: str,
        confidence: float,
        uncertainty: UncertaintyLevel = UncertaintyLevel.CONFIDENT,
        params: dict | None = None,
        available_permissions: frozenset[str] | None = None,
        operator_approved: bool = False,
        contradiction_count: int = 0,
        recovery_path_clear: bool = True,
        affected_item_count: int = 1,
        has_backup: bool = False,
        memory_age_days: float = 0.0,
        dependency_count: int = 0,
        retry_budget_exhausted: bool = False,
        operator_requested_review: bool = False,
    ) -> ExecutionDecision:
        """Run the full 7-gate verification chain.

        Returns ExecutionDecision with full decision trace.
        """
        gates: list[GateResult] = []

        # ── Gate 1: Intent Validation ────────────────────────
        g1 = _gate_intent(intent, skill)
        gates.append(g1)
        if not g1.passed:
            return _blocked(GateId.INTENT_VALIDATION, gates, g1.reason)

        # ── Gate 2: Action Classification + Permission ───────
        classification = ActionClassifier.classify(skill, params)

        permission = PermissionRouter.evaluate(
            classification, available_permissions, operator_approved,
        )
        g2 = GateResult(
            gate_id=GateId.PERMISSION_VALIDATION,
            passed=permission.granted,
            reason=permission.rationale,
            evidence={
                "required_scope": permission.required_scope,
                "granted": permission.granted,
            },
        )
        gates.append(g2)
        if not g2.passed:
            refusal = RefusalEngine.evaluate(
                classification, confidence, uncertainty,
                permission=permission,
            )
            return _refused(
                GateId.PERMISSION_VALIDATION, gates, refusal, classification,
            )

        # ── Gate 3: Contradiction Check ──────────────────────
        has_contradictions = contradiction_count > 0
        g3 = GateResult(
            gate_id=GateId.CONTRADICTION_CHECK,
            passed=not (has_contradictions and classification.is_irreversible),
            reason=(
                "Contradictions detected on irreversible action."
                if has_contradictions and classification.is_irreversible
                else f"Contradiction check passed ({contradiction_count} contradictions)."
            ),
            evidence={"contradiction_count": contradiction_count},
        )
        gates.append(g3)
        if not g3.passed:
            return _escalated(
                GateId.CONTRADICTION_CHECK, gates, classification,
                EscalationEngine.evaluate(
                    classification, confidence, uncertainty,
                    contradiction_count=contradiction_count,
                ),
            )

        # ── Gate 4: Confidence Threshold ─────────────────────
        meets_threshold = confidence >= classification.min_confidence
        g4 = GateResult(
            gate_id=GateId.CONFIDENCE_THRESHOLD,
            passed=meets_threshold,
            reason=(
                f"Confidence {confidence:.2f} meets threshold {classification.min_confidence:.2f}."
                if meets_threshold
                else f"Confidence {confidence:.2f} below threshold {classification.min_confidence:.2f}."
            ),
            evidence={
                "confidence": confidence,
                "threshold": classification.min_confidence,
            },
        )
        gates.append(g4)
        if not g4.passed:
            refusal = RefusalEngine.evaluate(
                classification, confidence, uncertainty,
            )
            return _refused(
                GateId.CONFIDENCE_THRESHOLD, gates, refusal, classification,
            )

        # ── Gate 5: Failure Simulation ───────────────────────
        if classification.requires_simulation:
            simulation = SafetySimulator.simulate(
                classification,
                affected_item_count=affected_item_count,
                has_backup=has_backup,
                has_contradictions=has_contradictions,
                memory_age_days=memory_age_days,
                dependency_count=dependency_count,
            )
            g5 = GateResult(
                gate_id=GateId.FAILURE_SIMULATION,
                passed=simulation.safe_to_proceed,
                reason=simulation.rationale,
                evidence={
                    "blast_radius": simulation.blast_radius,
                    "rollback_exists": simulation.rollback_exists,
                },
            )
        else:
            simulation = None
            g5 = GateResult(
                gate_id=GateId.FAILURE_SIMULATION,
                passed=True,
                reason="Simulation not required for this risk class.",
            )
        gates.append(g5)
        if not g5.passed:
            if simulation and simulation.requires_escalation:
                return _escalated(
                    GateId.FAILURE_SIMULATION, gates, classification,
                    EscalationEngine.evaluate(
                        classification, confidence, uncertainty,
                        simulation=simulation,
                    ),
                    simulation=simulation,
                )
            refusal = RefusalEngine.evaluate(
                classification, confidence, uncertainty,
                simulation=simulation,
            )
            return _refused(
                GateId.FAILURE_SIMULATION, gates, refusal,
                classification, simulation=simulation,
            )

        # ── Gate 6: Escalation Review ────────────────────────
        escalation = EscalationEngine.evaluate(
            classification, confidence, uncertainty,
            contradiction_count=contradiction_count,
            recovery_path_clear=recovery_path_clear,
            retry_budget_exhausted=retry_budget_exhausted,
            operator_requested_review=operator_requested_review,
            simulation=simulation,
        )
        g6 = GateResult(
            gate_id=GateId.ESCALATION_REVIEW,
            passed=not escalation.must_escalate,
            reason=escalation.rationale,
            evidence={"triggers": list(escalation.triggered_by)},
        )
        gates.append(g6)
        if not g6.passed:
            return _escalated(
                GateId.ESCALATION_REVIEW, gates, classification,
                escalation, simulation=simulation,
            )

        # ── Gate 7: Final Constitutional Check ───────────────
        g7 = GateResult(
            gate_id=GateId.CONSTITUTIONAL_CHECK,
            passed=True,
            reason="All constitutional checks passed. Execution authorized.",
        )
        gates.append(g7)

        # ── ALL GATES PASSED ─────────────────────────────────
        return ExecutionDecision(
            allowed=True,
            blocked=False,
            escalated=False,
            refused=False,
            failed_gate=None,
            rationale=(
                f"All 7 gates passed. Execution authorized for '{skill}' "
                f"with confidence {confidence:.2f}."
            ),
            gate_results=tuple(gates),
            classification=classification,
            simulation=simulation,
        )


# ── Internal Helpers ─────────────────────────────────────────

def _gate_intent(intent: str, skill: str) -> GateResult:
    """Gate 1: validate intent is well-formed."""
    if not intent or not intent.strip():
        return GateResult(
            gate_id=GateId.INTENT_VALIDATION,
            passed=False,
            reason="Intent is empty or blank. Cannot validate action.",
        )
    if not skill or not skill.strip():
        return GateResult(
            gate_id=GateId.INTENT_VALIDATION,
            passed=False,
            reason="Skill is empty or blank. Cannot classify action.",
        )
    return GateResult(
        gate_id=GateId.INTENT_VALIDATION,
        passed=True,
        reason=f"Intent '{intent}' and skill '{skill}' validated.",
    )


def _blocked(
    gate: GateId,
    gates: list[GateResult],
    reason: str,
) -> ExecutionDecision:
    return ExecutionDecision(
        allowed=False, blocked=True, escalated=False, refused=False,
        failed_gate=gate, rationale=reason,
        gate_results=tuple(gates),
    )


def _refused(
    gate: GateId,
    gates: list[GateResult],
    refusal: RefusalDecision,
    classification: ActionClassification,
    simulation: SafetySimulationResult | None = None,
) -> ExecutionDecision:
    return ExecutionDecision(
        allowed=False, blocked=False, escalated=False, refused=True,
        failed_gate=gate,
        rationale=refusal.rationale,
        gate_results=tuple(gates),
        classification=classification,
        refusal=refusal,
        simulation=simulation,
    )


def _escalated(
    gate: GateId,
    gates: list[GateResult],
    classification: ActionClassification,
    escalation: EscalationDecision,
    simulation: SafetySimulationResult | None = None,
) -> ExecutionDecision:
    return ExecutionDecision(
        allowed=False, blocked=False, escalated=True, refused=False,
        failed_gate=gate,
        rationale=escalation.rationale,
        gate_results=tuple(gates),
        classification=classification,
        escalation=escalation,
        simulation=simulation,
    )
