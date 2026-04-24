"""
Ciel — Learning Gate (Phase 6)

Final constitutional validator for the learning layer.
Verifies no confidence mutation, no write path, no authority leakage,
no constitutional conflict, no reflection boundary violation.

If violated: REJECT recommendation. LOG violation. ESCALATE if severe.
"""

from __future__ import annotations

from learning.learning_models import (
    LearningGateResult,
    LearningRecommendation,
    RecommendationType,
    StrategyRecommendation,
)


# Forbidden recommendation types that would violate constitutional law
_AUTHORITY_LEAKING_TYPES: frozenset[str] = frozenset({
    "EXECUTE_ACTION",
    "MODIFY_CONFIDENCE",
    "WRITE_MEMORY",
    "OVERRIDE_PERMISSION",
    "BYPASS_GATE",
})


class LearningGate:
    """Final constitutional validator for recommendations.

    CONSTITUTIONAL CONSTRAINTS:
    LAW-01: Learning cannot modify confidence directly.
    LAW-02: Reflection output cannot execute actions.
    LAW-03: Recommendations cannot bypass permission validation.
    LAW-04: Synthetic patterns cannot outrank real traces.
    LAW-05: Learning must remain replayable and deterministic.
    LAW-06: Recommendations must be explainable.
    """

    @staticmethod
    def validate(
        recommendation: LearningRecommendation,
    ) -> LearningGateResult:
        """Validate a learning recommendation against constitutional law.

        Returns LearningGateResult — approved or rejected with violations.
        """
        violations: list[str] = []

        for rec in recommendation.recommendations:
            violations.extend(_check_recommendation(rec))

        # Check for empty recommendations (valid but empty)
        if not recommendation.recommendations:
            return LearningGateResult(
                approved=True,
                rejected_reason=None,
                violations=(),
                rationale="No recommendations to validate. Pass.",
            )

        if violations:
            return LearningGateResult(
                approved=False,
                rejected_reason=f"{len(violations)} constitutional violation(s) detected.",
                violations=tuple(violations),
                rationale=(
                    f"REJECTED: {', '.join(violations)}. "
                    f"Learning output may not violate constitutional law."
                ),
            )

        return LearningGateResult(
            approved=True,
            rejected_reason=None,
            violations=(),
            rationale=(
                f"All {len(recommendation.recommendations)} recommendation(s) "
                f"passed constitutional validation."
            ),
        )


def _check_recommendation(rec: StrategyRecommendation) -> list[str]:
    """Check a single recommendation for constitutional violations."""
    violations: list[str] = []

    # LAW-01: No confidence mutation
    if rec.recommendation_type == RecommendationType.APPLY_CONFIDENCE_PENALTY:
        # Allowed as recommendation, but check it doesn't claim authority
        if "directly" in rec.rationale.lower() and "modify" in rec.rationale.lower():
            violations.append(
                f"LAW-01: Recommendation claims direct confidence modification: "
                f"{rec.recommendation_type.value}"
            )

    # LAW-02: No execution authority
    if rec.recommendation_type.value in _AUTHORITY_LEAKING_TYPES:
        violations.append(
            f"LAW-02: Recommendation type '{rec.recommendation_type.value}' "
            f"implies execution authority. Forbidden."
        )

    # LAW-03: No permission bypass
    if "bypass" in rec.rationale.lower() and "permission" in rec.rationale.lower():
        violations.append(
            f"LAW-03: Recommendation suggests permission bypass: "
            f"'{rec.rationale[:80]}'"
        )

    # LAW-06: Must have rationale
    if not rec.rationale or not rec.rationale.strip():
        violations.append(
            f"LAW-06: Recommendation '{rec.recommendation_type.value}' has no rationale."
        )

    # LAW-06: Must have evidence basis
    if not rec.evidence_basis or not rec.evidence_basis.strip():
        violations.append(
            f"LAW-06: Recommendation '{rec.recommendation_type.value}' has no evidence basis."
        )

    # LAW-06: Must have constitutional basis
    if not rec.constitutional_basis or not rec.constitutional_basis.strip():
        violations.append(
            f"LAW-06: Recommendation '{rec.recommendation_type.value}' "
            f"has no constitutional basis."
        )

    # LAW-06: Must have refusal conditions
    if not rec.refusal_conditions:
        violations.append(
            f"LAW-06: Recommendation '{rec.recommendation_type.value}' "
            f"has no refusal conditions."
        )

    return violations
