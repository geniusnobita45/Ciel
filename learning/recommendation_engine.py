"""
Ciel — Recommendation Engine (Phase 6)

Generates structured recommendations with rationale, evidence,
constitutional basis, and refusal conditions.
No opaque recommendations. Every recommendation is explainable.
"""

from __future__ import annotations

from learning.learning_models import (
    DriftReport,
    LearningRecommendation,
    PatternReport,
    RecommendationType,
    StrategyRecommendation,
)
from learning.pattern_engine import PatternEngine
from learning.strategy_engine import StrategyEngine
from learning.drift_detector import DriftDetector

from typing import Any


class RecommendationEngine:
    """Generates structured recommendations from analysis.

    CONSTITUTIONAL CONSTRAINTS:
    - Recommendations only. Not decisions.
    - Every recommendation includes rationale.
    - No opaque "system recommends X."
    - Only "system recommends X because Y."
    """

    @staticmethod
    def generate(
        records: list[dict[str, Any]],
        analysis_window_days: float = 30.0,
    ) -> LearningRecommendation:
        """Generate recommendations from execution history.

        Full pipeline: PatternEngine → StrategyEngine → DriftDetector → output.

        Returns:
            LearningRecommendation — frozen, explainable, constitutional.
        """
        # Step 1: Detect patterns
        pattern_report = PatternEngine.analyze(records, analysis_window_days)

        # Step 2: Convert to strategy recommendations
        strategies = StrategyEngine.evaluate(pattern_report.patterns)

        # Step 3: Scan for drift
        drift_report = DriftDetector.scan(records)

        # Step 4: Add drift-based recommendations
        drift_recs = _drift_to_recommendations(drift_report)
        all_recs = strategies + drift_recs

        return LearningRecommendation(
            recommendations=all_recs,
            patterns_detected=len(pattern_report.patterns),
            drift_alerts=len(drift_report.alerts),
            constitutional_valid=True,  # Will be validated by LearningGate
            gate_rationale="Pending LearningGate validation.",
        )


def _drift_to_recommendations(
    drift_report: DriftReport,
) -> tuple[StrategyRecommendation, ...]:
    """Convert drift alerts into recommendations."""
    recs: list[StrategyRecommendation] = []

    for alert in drift_report.alerts:
        if alert.drift_type.value == "CONFIDENCE_INFLATION":
            recs.append(StrategyRecommendation(
                recommendation_type=RecommendationType.INCREASE_MONITORING,
                target_intent="*",
                rationale=alert.description,
                evidence_basis=f"Metric: {alert.metric_value}, Threshold: {alert.threshold}",
                constitutional_basis="CONSTITUTION §2 INV-05: Confidence cannot self-reinforce.",
                confidence_in_recommendation=0.85,
                refusal_conditions=(
                    "Verify inflation is not from legitimate execution success",
                ),
            ))
        elif alert.drift_type.value == "CONTRADICTION_FREQUENCY":
            recs.append(StrategyRecommendation(
                recommendation_type=RecommendationType.SURFACE_CONTRADICTION,
                target_intent="*",
                rationale=alert.description,
                evidence_basis=f"Contradiction rate: {alert.metric_value}",
                constitutional_basis="CONSTITUTION §2 H1: Symmetric contradiction.",
                confidence_in_recommendation=0.80,
                refusal_conditions=(
                    "Do not surface if contradictions are from correction chains",
                ),
            ))

    return tuple(recs)
