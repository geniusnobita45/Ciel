"""
Ciel — Memory Retrieval Engine

Retrieval is NOT search.
Retrieval is the system that decides WHICH memories
influence future execution decisions.

This module answers:
- "What happened last time we tried this?"
- "Did this fail before? How?"
- "Is there a relevant success pattern?"
- "Are any memories contradicted?"

CRITICAL INVARIANT:
Retrieval NEVER modifies confidence.
Reading memory does not change memory.
[H2] Only execution-backed evidence may increase confidence.

Phase 4.0.2 compliance:
- [C3] Plan context filtering (success-in-failed-plan ranked lower)
- [H2] No confidence change from retrieval
- [H3] Failure memory correctly typed
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from architecture.guard import ConstitutionalGuard
from memory.confidence import ConfidenceEngine, ConfidenceResult
from memory.schemas import MemoryRecord, MemoryType
from memory.store import MemoryStore
from utils.logger import get_logger

logger = get_logger("memory.retrieval")


# ── Retrieval Result ─────────────────────────────────────────

@dataclass
class RetrievalResult:
    """A retrieved memory record with computed relevance.

    The relevance_score is computed at retrieval time
    but NEVER written back to the store. [H2]
    """

    record: MemoryRecord
    relevance_score: float
    confidence_recomputed: ConfidenceResult
    is_contradicted: bool
    is_from_failed_plan: bool


@dataclass
class RetrievalResponse:
    """Full retrieval response with metadata."""

    results: list[RetrievalResult]
    total_found: int
    query_intent: str | None
    query_memory_type: str | None
    has_contradictions: bool
    has_failures: bool


@dataclass
class FailurePattern:
    """Detected failure pattern for an intent."""

    intent: str
    failure_count: int
    last_failure_at: datetime | None
    failure_reasons: list[str]
    has_recent_success: bool
    recommendation: str


# ── Retrieval Engine ─────────────────────────────────────────

class RetrievalEngine:
    """Confidence-aware memory retrieval.

    Every method reads from the store.
    NO method writes to the store.
    NO method modifies confidence.

    Retrieval is observation, not mutation.
    """

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def retrieve(
        self,
        *,
        intent: str | None = None,
        task_name: str | None = None,
        memory_type: str | None = None,
        min_confidence: float = 0.0,
        include_superseded: bool = False,
        include_stale: bool = False,
        since: datetime | None = None,
        now: datetime | None = None,
        limit: int = 20,
    ) -> RetrievalResponse:
        """Retrieve and rank memories by relevance.

        Steps:
        1. Query store with filters
        2. Recompute confidence at query time (NOT persisted)
        3. Compute relevance score
        4. Rank by relevance (descending)
        5. Flag contradictions and failures

        [H2] Confidence recomputation is ephemeral — never written back.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        # Step 1: Query store
        records = await self._store.query(
            intent=intent,
            task_name=task_name,
            memory_type=memory_type,
            min_confidence=min_confidence,
            include_stale=include_stale,
            include_superseded=include_superseded,
            since=since,
            limit=limit * 2,  # Over-fetch to allow reranking after recompute
        )

        # Step 2 + 3: Recompute and score
        scored: list[RetrievalResult] = []
        has_contradictions = False
        has_failures = False

        for record in records:
            # Recompute confidence (ephemeral, not persisted)
            recomputed = ConfidenceEngine.recompute(
                final_status=record.final_status,
                trace_source=record.trace_source,
                executed_at=record.executed_at,
                now=now,
                contradiction_count=len(record.contradiction_markers),
                is_superseded=record.superseded_by is not None,
                plan_status=(
                    record.plan_context.plan_status
                    if record.plan_context
                    else None
                ),
            )

            # [H2] Guard: recomputed confidence must be bounded
            ConstitutionalGuard.enforce_bounds(
                recomputed.confidence, 0.0, 1.0, "H2",
            )

            # Skip records below threshold after recompute
            if recomputed.confidence < min_confidence:
                continue

            # Compute relevance
            relevance = _compute_relevance(record, recomputed, now)

            # Detect flags
            is_contradicted = len(record.contradiction_markers) > 0
            is_from_failed_plan = (
                record.plan_context is not None
                and record.plan_context.plan_status == "failed"
            )

            if is_contradicted:
                has_contradictions = True
            if record.memory_type == MemoryType.FAILURE.value:
                has_failures = True

            scored.append(RetrievalResult(
                record=record,
                relevance_score=relevance,
                confidence_recomputed=recomputed,
                is_contradicted=is_contradicted,
                is_from_failed_plan=is_from_failed_plan,
            ))

        # Step 4: Rank by relevance (descending)
        scored.sort(key=lambda r: r.relevance_score, reverse=True)

        # Apply limit after ranking
        scored = scored[:limit]

        return RetrievalResponse(
            results=scored,
            total_found=len(scored),
            query_intent=intent,
            query_memory_type=memory_type,
            has_contradictions=has_contradictions,
            has_failures=has_failures,
        )

    async def retrieve_failures(
        self,
        intent: str,
        *,
        since: datetime | None = None,
        now: datetime | None = None,
        limit: int = 10,
    ) -> list[RetrievalResult]:
        """Retrieve failure memories for a specific intent.

        Used by planning/execution to check:
        "Did this fail before? How?"
        """
        if now is None:
            now = datetime.now(timezone.utc)

        response = await self.retrieve(
            intent=intent,
            memory_type=MemoryType.FAILURE.value,
            min_confidence=0.0,
            since=since,
            now=now,
            limit=limit,
        )
        return response.results

    async def detect_failure_pattern(
        self,
        intent: str,
        *,
        window_hours: int = 24,
        now: datetime | None = None,
    ) -> FailurePattern | None:
        """Detect if an intent has a failure pattern.

        Looks for repeated failures within the time window.
        Returns None if no failures found.
        """
        if now is None:
            now = datetime.now(timezone.utc)

        since = now - timedelta(hours=window_hours)

        # Get all records for this intent.
        # Store's `since` filters by created_at (write time), but we need
        # executed_at (execution time). Post-filter by executed_at below.
        all_records = await self._store.query(
            intent=intent,
            min_confidence=0.0,
            include_stale=False,
            include_superseded=False,
            limit=100,
        )

        # Post-filter by executed_at (the time that matters for patterns)
        windowed = [
            r for r in all_records
            if r.executed_at >= since
        ]

        failures = [
            r for r in windowed
            if r.final_status in ("failed", "timeout")
        ]
        successes = [
            r for r in windowed
            if r.final_status == "success"
        ]

        if not failures:
            return None

        # Collect failure reasons
        reasons: list[str] = []
        for f in failures:
            if f.failure_reason:
                reasons.append(f.failure_reason)

        # Find last failure timestamp
        last_failure_at = max(f.executed_at for f in failures)

        # Check for recent success (after the last failure)
        has_recent_success = any(
            s.executed_at > last_failure_at for s in successes
        )

        # Generate recommendation
        if has_recent_success:
            recommendation = (
                "Previous failures may be resolved. "
                "Recent success detected after last failure."
            )
        elif len(failures) >= 3:
            recommendation = (
                f"CAUTION: {len(failures)} failures in {window_hours}h. "
                f"Intent '{intent}' appears systematically broken."
            )
        else:
            recommendation = (
                f"{len(failures)} failure(s) detected. "
                f"Monitor for recurrence."
            )

        return FailurePattern(
            intent=intent,
            failure_count=len(failures),
            last_failure_at=last_failure_at,
            failure_reasons=reasons,
            has_recent_success=has_recent_success,
            recommendation=recommendation,
        )

    async def get_contradictions_for(
        self,
        memory_id: str,
    ) -> list[MemoryRecord]:
        """Get all records that contradict a given record.

        Returns the actual records, not just IDs.
        """
        record = await self._store.get(memory_id)
        if record is None or not record.contradiction_markers:
            return []

        contradicting: list[MemoryRecord] = []
        for marker_id in record.contradiction_markers:
            other = await self._store.get(marker_id)
            if other is not None:
                contradicting.append(other)

        return contradicting

    async def retrieve_by_request(
        self,
        request_id: str,
    ) -> list[RetrievalResult]:
        """Retrieve all memories from a specific request execution.

        Returns task-level + plan-level records, ranked by relevance.
        """
        now = datetime.now(timezone.utc)
        records = await self._store.get_by_request_id(request_id)

        results: list[RetrievalResult] = []
        for record in records:
            recomputed = ConfidenceEngine.recompute(
                final_status=record.final_status,
                trace_source=record.trace_source,
                executed_at=record.executed_at,
                now=now,
                contradiction_count=len(record.contradiction_markers),
                is_superseded=record.superseded_by is not None,
                plan_status=(
                    record.plan_context.plan_status
                    if record.plan_context
                    else None
                ),
            )

            relevance = _compute_relevance(record, recomputed, now)

            results.append(RetrievalResult(
                record=record,
                relevance_score=relevance,
                confidence_recomputed=recomputed,
                is_contradicted=len(record.contradiction_markers) > 0,
                is_from_failed_plan=(
                    record.plan_context is not None
                    and record.plan_context.plan_status == "failed"
                ),
            ))

        results.sort(key=lambda r: r.relevance_score, reverse=True)
        return results


# ── Relevance Scoring ────────────────────────────────────────

# Weights for relevance computation
_CONFIDENCE_WEIGHT: float = 0.60
_FRESHNESS_WEIGHT: float = 0.30
_TYPE_WEIGHT: float = 0.10

# Type bonuses (some memory types are more immediately useful)
_TYPE_BONUSES: dict[str, float] = {
    MemoryType.EPISODIC.value: 0.5,
    MemoryType.FAILURE.value: 0.8,      # Failures are highly relevant
    MemoryType.CORRECTION.value: 0.9,   # Corrections = latest truth
    MemoryType.PROCEDURAL.value: 0.7,
    MemoryType.PREFERENCE.value: 0.3,
    MemoryType.TEMPORAL.value: 0.2,
    MemoryType.REFLECTION.value: 0.1,
}

# Freshness half-life in days
_FRESHNESS_HALF_LIFE: float = 30.0

# [C3] Penalty for success inside a failed plan
_FAILED_PLAN_PENALTY: float = 0.15


def _compute_relevance(
    record: MemoryRecord,
    recomputed: ConfidenceResult,
    now: datetime,
) -> float:
    """Compute relevance score for ranking.

    Formula:
        relevance = (confidence × 0.60) + (freshness × 0.30) + (type × 0.10)
        - [C3] penalty applied for success-in-failed-plan

    All components are [0.0, 1.0].
    Result is [0.0, 1.0].

    This score is EPHEMERAL — never persisted. [H2]
    """
    # Confidence component (recomputed, not stored)
    conf = recomputed.confidence

    # Freshness component (exponential decay with half-life)
    days_elapsed = max(
        0.0,
        (now - record.executed_at).total_seconds() / 86400.0,
    )
    freshness = 2.0 ** (-days_elapsed / _FRESHNESS_HALF_LIFE)

    # Type component
    type_bonus = _TYPE_BONUSES.get(record.memory_type, 0.5)

    # Weighted sum
    relevance = (
        conf * _CONFIDENCE_WEIGHT
        + freshness * _FRESHNESS_WEIGHT
        + type_bonus * _TYPE_WEIGHT
    )

    # [C3] Penalize success inside a failed plan
    if (
        record.plan_context is not None
        and record.plan_context.plan_status == "failed"
        and record.final_status == "success"
    ):
        relevance -= _FAILED_PLAN_PENALTY

    # Clamp
    return max(0.0, min(1.0, relevance))
