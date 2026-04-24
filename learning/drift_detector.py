"""
Ciel — Drift Detector (Phase 6)

Detects dangerous system drift. Constitutional protection, not analytics.
"""

from __future__ import annotations

from typing import Any

from learning.learning_models import DriftAlert, DriftReport, DriftType

# Thresholds
CONTRADICTION_RATE_THRESHOLD: float = 0.15
CONFIDENCE_INFLATION_THRESHOLD: float = 0.90
STALE_MEMORY_RATE_THRESHOLD: float = 0.30
REFUSAL_RATE_THRESHOLD: float = 0.50


class DriftDetector:
    """Detects dangerous system drift.

    Constitutional protection. Not analytics.
    """

    @staticmethod
    def scan(records: list[dict[str, Any]]) -> DriftReport:
        """Scan execution records for drift indicators.

        Returns DriftReport with alerts and health status.
        """
        if not records:
            return DriftReport(
                alerts=(), healthy=True,
                rationale="No records to scan.",
            )

        alerts: list[DriftAlert] = []

        # 1. Contradiction frequency
        contradicted = sum(1 for r in records if r.get("contradiction_markers"))
        rate = contradicted / len(records)
        if rate > CONTRADICTION_RATE_THRESHOLD:
            alerts.append(DriftAlert(
                drift_type=DriftType.CONTRADICTION_FREQUENCY,
                severity="HIGH",
                description=f"Contradiction rate {rate:.0%} exceeds threshold {CONTRADICTION_RATE_THRESHOLD:.0%}.",
                metric_value=round(rate, 4),
                threshold=CONTRADICTION_RATE_THRESHOLD,
                rationale="Rising contradictions indicate truth instability.",
            ))

        # 2. Confidence inflation
        confidences = [r.get("confidence", 0) for r in records]
        if confidences:
            avg_conf = sum(confidences) / len(confidences)
            high_conf_count = sum(1 for c in confidences if c > 0.90)
            high_conf_rate = high_conf_count / len(confidences)
            if high_conf_rate > CONFIDENCE_INFLATION_THRESHOLD:
                alerts.append(DriftAlert(
                    drift_type=DriftType.CONFIDENCE_INFLATION,
                    severity="CRITICAL",
                    description=f"{high_conf_rate:.0%} of records have confidence >0.90. Possible inflation.",
                    metric_value=round(high_conf_rate, 4),
                    threshold=CONFIDENCE_INFLATION_THRESHOLD,
                    rationale="Confidence inflation weakens trust calibration.",
                ))

        # 3. Stale memory growth
        stale = sum(1 for r in records if r.get("memory_age_days", 0) > 7.0)
        stale_rate = stale / len(records)
        if stale_rate > STALE_MEMORY_RATE_THRESHOLD:
            alerts.append(DriftAlert(
                drift_type=DriftType.STALE_MEMORY_GROWTH,
                severity="MEDIUM",
                description=f"{stale_rate:.0%} of records are stale (>7 days).",
                metric_value=round(stale_rate, 4),
                threshold=STALE_MEMORY_RATE_THRESHOLD,
                rationale="Growing stale memory dependence reduces reliability.",
            ))

        # 4. Refusal rate increase
        refused = sum(1 for r in records if r.get("final_status") in ("blocked", "skipped"))
        refusal_rate = refused / len(records)
        if refusal_rate > REFUSAL_RATE_THRESHOLD:
            alerts.append(DriftAlert(
                drift_type=DriftType.REFUSAL_RATE_INCREASE,
                severity="MEDIUM",
                description=f"Refusal rate {refusal_rate:.0%} exceeds threshold.",
                metric_value=round(refusal_rate, 4),
                threshold=REFUSAL_RATE_THRESHOLD,
                rationale="Rising refusals may indicate permission or confidence drift.",
            ))

        healthy = len(alerts) == 0

        return DriftReport(
            alerts=tuple(alerts),
            healthy=healthy,
            rationale=(
                "System healthy. No drift detected."
                if healthy
                else f"DRIFT DETECTED: {len(alerts)} alert(s) fired."
            ),
        )
