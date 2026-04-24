"""
Ciel — Strategy Engine (Phase 6)

Converts detected patterns into strategy recommendations.
Proposes. Never decides. Never overrides execution gate.
"""

from __future__ import annotations

from learning.learning_models import (
    DetectedPattern,
    PatternType,
    RecommendationType,
    StrategyRecommendation,
)


class StrategyEngine:
    """Converts patterns into strategy recommendations.

    CONSTITUTIONAL CONSTRAINTS:
    - Does NOT modify planner behavior
    - Does NOT override execution gate
    - Does NOT create execution permissions
    - Proposes only. Never decides.
    """

    @staticmethod
    def evaluate(
        patterns: tuple[DetectedPattern, ...],
    ) -> tuple[StrategyRecommendation, ...]:
        """Generate strategy recommendations from patterns.

        Returns tuple of frozen, explainable recommendations.
        """
        if not patterns:
            return ()

        recommendations: list[StrategyRecommendation] = []

        for pattern in patterns:
            recs = _pattern_to_recommendations(pattern)
            recommendations.extend(recs)

        return tuple(recommendations)


def _pattern_to_recommendations(
    pattern: DetectedPattern,
) -> list[StrategyRecommendation]:
    """Map a single pattern to one or more recommendations."""
    recs: list[StrategyRecommendation] = []

    if pattern.pattern_type == PatternType.REPEATED_FAILURE:
        rate = pattern.evidence.get("rate", 0)
        recs.append(StrategyRecommendation(
            recommendation_type=RecommendationType.ESCALATE_EARLIER,
            target_intent=pattern.intent,
            rationale=(
                f"Intent '{pattern.intent}' fails {rate:.0%}. "
                f"Recommend escalation after fewer retries."
            ),
            evidence_basis=f"{pattern.occurrence_count} failures observed.",
            constitutional_basis="AUTONOMY_DOCTRINE §5: Escalation is success.",
            confidence_in_recommendation=pattern.confidence_in_pattern,
            refusal_conditions=(
                "Do not apply if recent success rate has improved",
                "Do not apply if failure cause has been resolved",
            ),
        ))

    elif pattern.pattern_type == PatternType.RETRY_LOOP:
        recs.append(StrategyRecommendation(
            recommendation_type=RecommendationType.REDUCE_RETRY_BUDGET,
            target_intent=pattern.intent,
            rationale=(
                f"Intent '{pattern.intent}' enters retry loops. "
                f"Retrying the same unknown is not intelligence."
            ),
            evidence_basis=f"{pattern.occurrence_count} high-retry executions observed.",
            constitutional_basis="AUTONOMY_DOCTRINE §6: Retry governance.",
            confidence_in_recommendation=pattern.confidence_in_pattern,
            refusal_conditions=(
                "Do not apply if new evidence supports retry",
                "Do not reduce below 1 retry for reversible actions",
            ),
        ))

    elif pattern.pattern_type == PatternType.SYNTHETIC_OVERESTIMATE:
        recs.append(StrategyRecommendation(
            recommendation_type=RecommendationType.APPLY_CONFIDENCE_PENALTY,
            target_intent=pattern.intent,
            rationale=(
                f"Synthetic traces overestimate success. "
                f"Delta: {pattern.evidence.get('delta', 0):.0%}."
            ),
            evidence_basis="Synthetic vs real trace comparison.",
            constitutional_basis="CONSTITUTION §2 INV-14: Synthetic < Real.",
            confidence_in_recommendation=pattern.confidence_in_pattern,
            refusal_conditions=(
                "Do not apply if sample size < 10",
                "Do not penalize below floor (0.10)",
            ),
        ))

    elif pattern.pattern_type == PatternType.STALE_DEPENDENCY:
        recs.append(StrategyRecommendation(
            recommendation_type=RecommendationType.FLAG_STALE_EVIDENCE,
            target_intent=pattern.intent,
            rationale=(
                f"Intent '{pattern.intent}' depends on {pattern.occurrence_count} "
                f"stale memories."
            ),
            evidence_basis="Memory age analysis.",
            constitutional_basis="CONSTITUTION §2: Fresh execution > old memory.",
            confidence_in_recommendation=pattern.confidence_in_pattern,
            refusal_conditions=(
                "Do not flag if recent execution confirms old evidence",
            ),
        ))

    elif pattern.pattern_type == PatternType.CONTRADICTION_TREND:
        recs.append(StrategyRecommendation(
            recommendation_type=RecommendationType.SURFACE_CONTRADICTION,
            target_intent=pattern.intent,
            rationale=f"High contradiction rate: {pattern.evidence.get('rate', 0):.0%}.",
            evidence_basis=f"{pattern.occurrence_count} contradicted records.",
            constitutional_basis="CONSTITUTION §2 H1: Symmetric contradiction.",
            confidence_in_recommendation=pattern.confidence_in_pattern,
            refusal_conditions=(
                "Do not surface if contradictions have been resolved",
            ),
        ))

    return recs
