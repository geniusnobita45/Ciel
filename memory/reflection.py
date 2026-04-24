"""
Ciel — Reflection Layer (R4-Compliant)

The system that synthesizes patterns from memory
WITHOUT creating new trust or modifying existing records.

CRITICAL INVARIANT:
Reflection is OBSERVATION, not MUTATION.
Reflections NEVER increase confidence of source records.
Reflections NEVER self-reinforce.

Reflection produces structured insights:
- Intent success rates
- Common failure patterns
- Temporal trends
- Confidence distributions

All outputs are computed, never stored as memory
(unless explicitly requested via a dedicated write path
with memory_type = "reflection").

Phase 4.0.2 compliance:
- [R4] Source-filtered, bounded
- [H2] No confidence increase from reflection
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from memory.schemas import MemoryRecord, MemoryType
from memory.store import MemoryStore
from utils.logger import get_logger

logger = get_logger("memory.reflection")


# ── Insight Data Structures ──────────────────────────────────

@dataclass
class IntentInsight:
    """Aggregated insight for a specific intent."""

    intent: str
    total_executions: int
    success_count: int
    failure_count: int
    timeout_count: int
    success_rate: float
    avg_confidence: float
    most_recent_at: datetime | None
    common_failure_reasons: list[str]
    has_contradictions: bool


@dataclass
class TemporalTrend:
    """Trend data for a time window."""

    window_label: str
    execution_count: int
    success_rate: float
    avg_confidence: float


@dataclass
class ReflectionReport:
    """Complete reflection report.

    This is a read-only, ephemeral output.
    It does NOT modify any memory records.
    It does NOT store itself unless explicitly requested.
    """

    generated_at: datetime
    total_records_analyzed: int
    intent_insights: list[IntentInsight]
    temporal_trends: list[TemporalTrend]
    confidence_distribution: dict[str, int]
    top_failure_reasons: list[tuple[str, int]]
    contradiction_count: int


# ── Reflection Engine ────────────────────────────────────────

class ReflectionEngine:
    """Bounded, source-filtered reflection.

    Every method reads from the store.
    NO method writes to the store.
    NO method modifies confidence.

    Reflection is analysis, not mutation. [R4]
    """

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def generate_report(
        self,
        *,
        intent: str | None = None,
        since: datetime | None = None,
        limit: int = 500,
    ) -> ReflectionReport:
        """Generate a reflection report from memory.

        Parameters:
            intent: Optional filter by intent.
            since: Optional temporal window.
            limit: Max records to analyze (bounded).

        Returns:
            ReflectionReport — ephemeral, never persisted.
        """
        now = datetime.now(timezone.utc)

        # Fetch records (bounded)
        records = await self._store.query(
            intent=intent,
            min_confidence=0.0,
            include_stale=False,
            include_superseded=False,
            since=since,
            limit=limit,
        )

        if not records:
            return ReflectionReport(
                generated_at=now,
                total_records_analyzed=0,
                intent_insights=[],
                temporal_trends=[],
                confidence_distribution={},
                top_failure_reasons=[],
                contradiction_count=0,
            )

        # Analyze
        intent_insights = self._compute_intent_insights(records)
        temporal_trends = self._compute_temporal_trends(records, now)
        conf_dist = self._compute_confidence_distribution(records)
        top_failures = self._compute_top_failures(records)
        contradiction_count = sum(
            1 for r in records if r.contradiction_markers
        )

        return ReflectionReport(
            generated_at=now,
            total_records_analyzed=len(records),
            intent_insights=intent_insights,
            temporal_trends=temporal_trends,
            confidence_distribution=conf_dist,
            top_failure_reasons=top_failures,
            contradiction_count=contradiction_count,
        )

    async def get_intent_insight(
        self,
        intent: str,
    ) -> IntentInsight | None:
        """Get insight for a specific intent.

        Returns None if no records found.
        """
        records = await self._store.query(
            intent=intent,
            min_confidence=0.0,
            include_stale=False,
            include_superseded=False,
            limit=200,
        )

        if not records:
            return None

        insights = self._compute_intent_insights(records)
        return insights[0] if insights else None

    # ── Internal Analysis (pure, stateless) ──────────────────

    @staticmethod
    def _compute_intent_insights(
        records: list[MemoryRecord],
    ) -> list[IntentInsight]:
        """Group records by intent and compute insights."""
        by_intent: dict[str, list[MemoryRecord]] = {}
        for r in records:
            by_intent.setdefault(r.intent, []).append(r)

        insights: list[IntentInsight] = []
        for intent, recs in sorted(by_intent.items()):
            total = len(recs)
            successes = sum(1 for r in recs if r.final_status == "success")
            failures = sum(
                1 for r in recs
                if r.final_status in ("failed",)
            )
            timeouts = sum(
                1 for r in recs if r.final_status == "timeout"
            )

            success_rate = successes / total if total > 0 else 0.0
            avg_conf = (
                sum(r.confidence for r in recs) / total
                if total > 0
                else 0.0
            )

            most_recent = max(
                (r.executed_at for r in recs),
                default=None,
            )

            # Collect failure reasons (deduplicated, top 5)
            reasons: list[str] = []
            for r in recs:
                if r.failure_reason and r.failure_reason not in reasons:
                    reasons.append(r.failure_reason)

            has_contradictions = any(
                r.contradiction_markers for r in recs
            )

            insights.append(IntentInsight(
                intent=intent,
                total_executions=total,
                success_count=successes,
                failure_count=failures,
                timeout_count=timeouts,
                success_rate=round(success_rate, 4),
                avg_confidence=round(avg_conf, 4),
                most_recent_at=most_recent,
                common_failure_reasons=reasons[:5],
                has_contradictions=has_contradictions,
            ))

        return insights

    @staticmethod
    def _compute_temporal_trends(
        records: list[MemoryRecord],
        now: datetime,
    ) -> list[TemporalTrend]:
        """Compute trends for last 24h, 7d, 30d windows."""
        windows = [
            ("last_24h", timedelta(hours=24)),
            ("last_7d", timedelta(days=7)),
            ("last_30d", timedelta(days=30)),
        ]

        trends: list[TemporalTrend] = []
        for label, delta in windows:
            cutoff = now - delta
            windowed = [
                r for r in records if r.executed_at >= cutoff
            ]

            if not windowed:
                trends.append(TemporalTrend(
                    window_label=label,
                    execution_count=0,
                    success_rate=0.0,
                    avg_confidence=0.0,
                ))
                continue

            total = len(windowed)
            successes = sum(
                1 for r in windowed if r.final_status == "success"
            )
            avg_conf = sum(r.confidence for r in windowed) / total

            trends.append(TemporalTrend(
                window_label=label,
                execution_count=total,
                success_rate=round(successes / total, 4),
                avg_confidence=round(avg_conf, 4),
            ))

        return trends

    @staticmethod
    def _compute_confidence_distribution(
        records: list[MemoryRecord],
    ) -> dict[str, int]:
        """Bucket confidence values into ranges."""
        buckets = {
            "0.0-0.2": 0,
            "0.2-0.4": 0,
            "0.4-0.6": 0,
            "0.6-0.8": 0,
            "0.8-1.0": 0,
        }

        for r in records:
            c = r.confidence
            if c < 0.2:
                buckets["0.0-0.2"] += 1
            elif c < 0.4:
                buckets["0.2-0.4"] += 1
            elif c < 0.6:
                buckets["0.4-0.6"] += 1
            elif c < 0.8:
                buckets["0.6-0.8"] += 1
            else:
                buckets["0.8-1.0"] += 1

        return buckets

    @staticmethod
    def _compute_top_failures(
        records: list[MemoryRecord],
    ) -> list[tuple[str, int]]:
        """Get top failure reasons by frequency."""
        reason_counts: dict[str, int] = {}
        for r in records:
            if r.failure_reason:
                reason_counts[r.failure_reason] = (
                    reason_counts.get(r.failure_reason, 0) + 1
                )

        sorted_reasons = sorted(
            reason_counts.items(),
            key=lambda x: x[1],
            reverse=True,
        )
        return sorted_reasons[:10]
