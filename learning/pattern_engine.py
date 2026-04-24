"""
Ciel — Pattern Engine (Phase 6)

Detects statistically meaningful patterns from execution history.
Pure. Deterministic. No write paths. No confidence mutation.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from learning.learning_models import (
    DetectedPattern,
    PatternReport,
    PatternType,
)

# Minimum occurrences to consider a pattern real, not noise
MIN_PATTERN_OCCURRENCES: int = 3
# Minimum failure rate to flag as repeated failure
REPEATED_FAILURE_THRESHOLD: float = 0.50
# Confidence threshold for synthetic overestimate detection
SYNTHETIC_OVERESTIMATE_DELTA: float = 0.10


class PatternEngine:
    """Detects patterns from execution history.

    CONSTITUTIONAL CONSTRAINTS:
    - Does NOT change confidence
    - Does NOT write to memory
    - Does NOT auto-correct records
    - Does NOT mutate execution state
    - Produces frozen, auditable PatternReport
    """

    @staticmethod
    def analyze(
        records: list[dict[str, Any]],
        analysis_window_days: float = 30.0,
    ) -> PatternReport:
        """Analyze execution records for patterns.

        Parameters:
            records: List of dicts with keys: intent, final_status,
                     confidence, trace_source, executed_at, retries,
                     contradiction_markers, memory_age_days
            analysis_window_days: Window for analysis.

        Returns:
            PatternReport — frozen, deterministic, auditable.
        """
        if not records:
            return PatternReport(
                patterns=(),
                total_records_analyzed=0,
                analysis_window_days=analysis_window_days,
                rationale="No records to analyze.",
            )

        patterns: list[DetectedPattern] = []

        # 1. Repeated failure detection
        patterns.extend(_detect_repeated_failures(records))

        # 2. Retry loop detection
        patterns.extend(_detect_retry_loops(records))

        # 3. Synthetic overestimate detection
        patterns.extend(_detect_synthetic_overestimates(records))

        # 4. Stale dependency detection
        patterns.extend(_detect_stale_dependencies(records))

        # 5. Contradiction trend detection
        patterns.extend(_detect_contradiction_trends(records))

        return PatternReport(
            patterns=tuple(patterns),
            total_records_analyzed=len(records),
            analysis_window_days=analysis_window_days,
            rationale=f"Analyzed {len(records)} records. Found {len(patterns)} patterns.",
        )


def _detect_repeated_failures(records: list[dict]) -> list[DetectedPattern]:
    """Detect intents with high failure rates."""
    by_intent: dict[str, list[dict]] = {}
    for r in records:
        by_intent.setdefault(r.get("intent", ""), []).append(r)

    patterns = []
    for intent, recs in by_intent.items():
        if not intent or len(recs) < MIN_PATTERN_OCCURRENCES:
            continue
        failures = sum(1 for r in recs if r.get("final_status") in ("failed", "timeout"))
        rate = failures / len(recs)
        if rate >= REPEATED_FAILURE_THRESHOLD:
            patterns.append(DetectedPattern(
                pattern_type=PatternType.REPEATED_FAILURE,
                intent=intent,
                description=f"Intent '{intent}' fails {rate:.0%} of the time ({failures}/{len(recs)}).",
                occurrence_count=failures,
                confidence_in_pattern=min(rate, 0.99),
                evidence={"total": len(recs), "failures": failures, "rate": round(rate, 4)},
            ))
    return patterns


def _detect_retry_loops(records: list[dict]) -> list[DetectedPattern]:
    """Detect intents with excessive retries without resolution."""
    by_intent: dict[str, list[dict]] = {}
    for r in records:
        by_intent.setdefault(r.get("intent", ""), []).append(r)

    patterns = []
    for intent, recs in by_intent.items():
        if not intent or len(recs) < MIN_PATTERN_OCCURRENCES:
            continue
        high_retry = [r for r in recs if r.get("retries", 0) >= 2]
        if len(high_retry) >= MIN_PATTERN_OCCURRENCES:
            still_failed = sum(1 for r in high_retry if r.get("final_status") != "success")
            if still_failed > len(high_retry) * 0.5:
                patterns.append(DetectedPattern(
                    pattern_type=PatternType.RETRY_LOOP,
                    intent=intent,
                    description=(
                        f"Intent '{intent}' enters retry loops: "
                        f"{len(high_retry)} executions with 2+ retries, "
                        f"{still_failed} still failed."
                    ),
                    occurrence_count=len(high_retry),
                    confidence_in_pattern=0.85,
                    evidence={
                        "high_retry_count": len(high_retry),
                        "still_failed": still_failed,
                    },
                ))
    return patterns


def _detect_synthetic_overestimates(records: list[dict]) -> list[DetectedPattern]:
    """Detect if synthetic traces overestimate confidence vs real traces."""
    synthetic = [r for r in records if r.get("trace_source") == "single_step_synthetic"]
    real = [r for r in records if r.get("trace_source") == "state_manager_full"]

    if len(synthetic) < MIN_PATTERN_OCCURRENCES or len(real) < MIN_PATTERN_OCCURRENCES:
        return []

    syn_avg = sum(r.get("confidence", 0) for r in synthetic) / len(synthetic)
    real_avg = sum(r.get("confidence", 0) for r in real) / len(real)

    # Check if synthetic success rate is significantly higher than real
    syn_success = sum(1 for r in synthetic if r.get("final_status") == "success") / len(synthetic)
    real_success = sum(1 for r in real if r.get("final_status") == "success") / len(real)

    if syn_success - real_success > SYNTHETIC_OVERESTIMATE_DELTA:
        return [DetectedPattern(
            pattern_type=PatternType.SYNTHETIC_OVERESTIMATE,
            intent="*",
            description=(
                f"Synthetic traces overestimate success by "
                f"{(syn_success - real_success):.0%}."
            ),
            occurrence_count=len(synthetic),
            confidence_in_pattern=0.80,
            evidence={
                "synthetic_success_rate": round(syn_success, 4),
                "real_success_rate": round(real_success, 4),
                "delta": round(syn_success - real_success, 4),
            },
        )]
    return []


def _detect_stale_dependencies(records: list[dict]) -> list[DetectedPattern]:
    """Detect intents relying heavily on stale memory."""
    stale_records = [r for r in records if r.get("memory_age_days", 0) > 7.0]

    if len(stale_records) < MIN_PATTERN_OCCURRENCES:
        return []

    by_intent: dict[str, int] = {}
    for r in stale_records:
        intent = r.get("intent", "")
        if intent:
            by_intent[intent] = by_intent.get(intent, 0) + 1

    patterns = []
    for intent, count in by_intent.items():
        if count >= MIN_PATTERN_OCCURRENCES:
            patterns.append(DetectedPattern(
                pattern_type=PatternType.STALE_DEPENDENCY,
                intent=intent,
                description=f"Intent '{intent}' depends on {count} stale memories (>7 days).",
                occurrence_count=count,
                confidence_in_pattern=0.75,
                evidence={"stale_count": count},
            ))
    return patterns


def _detect_contradiction_trends(records: list[dict]) -> list[DetectedPattern]:
    """Detect rising contradiction frequency."""
    contradicted = [r for r in records if r.get("contradiction_markers")]

    if len(contradicted) < MIN_PATTERN_OCCURRENCES:
        return []

    rate = len(contradicted) / len(records) if records else 0
    if rate > 0.15:
        return [DetectedPattern(
            pattern_type=PatternType.CONTRADICTION_TREND,
            intent="*",
            description=f"High contradiction rate: {rate:.0%} of records are contradicted.",
            occurrence_count=len(contradicted),
            confidence_in_pattern=min(rate * 2, 0.99),
            evidence={"contradicted": len(contradicted), "total": len(records), "rate": round(rate, 4)},
        )]
    return []
