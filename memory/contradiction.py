"""
Ciel — Contradiction Engine

Detects and resolves contradictions between memory records.

This is NOT a conflict-resolution optimizer.
This is a truth-integrity enforcement layer.

Two contradictory truths may both exist historically.
They must NEVER exist silently.

Phase 4.0.2 compliance:
- [H1] Atomic symmetric contradiction markers (both or neither)
- [C4] Fork-safe supersede chains (atomic insert + update)
- [R6] Version auto-incremented, never user-supplied

Four contradiction types:
1. STATUS: Same intent, opposite outcomes → mark both
2. OUTCOME: Same intent, both success, different outcomes → supersede
3. DUPLICATE: Same memory_id → rejected by SQLite PRIMARY KEY
4. TEMPORAL IMPOSSIBILITY: New record predates its superseder → hard reject
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from memory.schemas import (
    ALLOWED_MEMORY_STATUSES,
    MemoryRecord,
    MemoryType,
    derive_memory_id,
)
from memory.store import MemoryStore
from utils.logger import get_logger

logger = get_logger("memory.contradiction")


# ── Contradiction Types ──────────────────────────────────────

class ContradictionType:
    """Enumeration of contradiction types. Not an enum because
    these are just classification labels, not state."""

    STATUS = "status_contradiction"
    OUTCOME = "outcome_contradiction"
    TEMPORAL = "temporal_impossibility"
    NONE = "no_contradiction"


# ── Detection Result ─────────────────────────────────────────

@dataclass
class ContradictionResult:
    """Deterministic result from contradiction detection.

    No ambiguous states. Either:
    - type == NONE → no contradiction found
    - type == STATUS → conflicting_record is populated
    - type == OUTCOME → conflicting_record is populated
    - type == TEMPORAL → temporal impossibility (hard reject)
    """

    type: str
    conflicting_record: MemoryRecord | None = None
    reason: str = ""
    should_reject: bool = False


# ── Status Opposition Logic ──────────────────────────────────

_SUCCESS_STATUSES: frozenset[str] = frozenset({"success"})
_FAILURE_STATUSES: frozenset[str] = frozenset({
    "failed", "timeout",
})
_NEUTRAL_STATUSES: frozenset[str] = frozenset({
    "blocked", "skipped",
})


def _are_opposite_outcomes(status_a: str, status_b: str) -> bool:
    """Determine if two statuses represent opposite outcomes.

    success ↔ failed/timeout = opposite
    blocked/skipped ↔ anything = NOT opposite (neutral, never ran)
    """
    if status_a in _NEUTRAL_STATUSES or status_b in _NEUTRAL_STATUSES:
        return False

    a_success = status_a in _SUCCESS_STATUSES
    b_success = status_b in _SUCCESS_STATUSES

    return a_success != b_success


def _are_different_outcomes(record_a: MemoryRecord, record_b: MemoryRecord) -> bool:
    """Determine if two successful records have different structured outcomes.

    Both must be 'success' status with non-empty structured_outcome
    that meaningfully differ.
    """
    if record_a.final_status != "success" or record_b.final_status != "success":
        return False

    if not record_a.structured_outcome or not record_b.structured_outcome:
        return False

    return record_a.structured_outcome != record_b.structured_outcome


# ── Contradiction Engine ─────────────────────────────────────

# 24-hour window for contradiction detection
_CONTRADICTION_WINDOW = timedelta(hours=24)


class ContradictionEngine:
    """Detects and resolves contradictions in CIEL's memory.

    This engine is deterministic and explicit.
    No hidden behavior. No silent resolution.

    Every contradiction detected leads to an auditable action:
    - Status contradiction → both records marked (H1 atomic)
    - Outcome contradiction → supersede chain created (C4 atomic)
    - Temporal impossibility → hard reject
    - Duplicate → rejected by SQLite PRIMARY KEY (C1)
    """

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def detect(
        self,
        new_record: MemoryRecord,
    ) -> ContradictionResult:
        """Detect contradictions between a new record and existing memory.

        Check order:
        1. Temporal impossibility (hard reject)
        2. Status contradiction (opposite outcomes)
        3. Outcome contradiction (same success, different data)

        Duplicate detection is NOT done here — it is enforced
        by SQLite PRIMARY KEY at write time. [C1]

        Returns ContradictionResult with type and affected record.
        """
        # Get existing records with same intent (within window)
        # Must include superseded records for temporal impossibility check.
        existing = await self._store.query(
            intent=new_record.intent,
            include_stale=False,
            include_superseded=True,
            min_confidence=0.0,
            limit=50,
        )

        if not existing:
            return ContradictionResult(type=ContradictionType.NONE)

        for old in existing:
            # Skip plan-level records — only compare task-level
            if old.is_plan_level or new_record.is_plan_level:
                continue

            # Skip if same request (same execution run)
            if old.request_id == new_record.request_id:
                continue

            # ── Check 1: Temporal Impossibility ──────────────
            temporal = self._check_temporal_impossibility(new_record, old)
            if temporal is not None:
                return temporal

            # ── Check 2: Within contradiction window? ────────
            time_diff = abs(
                (new_record.executed_at - old.executed_at).total_seconds()
            )
            if time_diff > _CONTRADICTION_WINDOW.total_seconds():
                continue

            # ── Check 3: Status Contradiction ────────────────
            if _are_opposite_outcomes(new_record.final_status, old.final_status):
                return ContradictionResult(
                    type=ContradictionType.STATUS,
                    conflicting_record=old,
                    reason=(
                        f"Status contradiction: '{old.final_status}' "
                        f"vs '{new_record.final_status}' "
                        f"for intent '{new_record.intent}'"
                    ),
                )

            # ── Check 4: Outcome Contradiction ───────────────
            if _are_different_outcomes(new_record, old):
                return ContradictionResult(
                    type=ContradictionType.OUTCOME,
                    conflicting_record=old,
                    reason=(
                        f"Outcome contradiction: same intent "
                        f"'{new_record.intent}', both success, "
                        f"different structured_outcome"
                    ),
                )

        return ContradictionResult(type=ContradictionType.NONE)

    async def resolve(
        self,
        new_record: MemoryRecord,
        result: ContradictionResult,
    ) -> bool:
        """Resolve a detected contradiction.

        Returns True if the new record was written.
        Returns False if rejected.

        Resolution paths:
        - STATUS: write new record, then atomically mark both (H1)
        - OUTCOME: atomic supersede (C4)
        - TEMPORAL: reject (hard)
        - NONE: write normally
        """
        if result.type == ContradictionType.NONE:
            # No contradiction — normal write
            return True

        if result.type == ContradictionType.TEMPORAL:
            logger.critical(
                "temporal_impossibility_rejected",
                new_id=new_record.memory_id,
                reason=result.reason,
            )
            return False

        if result.type == ContradictionType.STATUS:
            return await self._resolve_status_contradiction(
                new_record, result,
            )

        if result.type == ContradictionType.OUTCOME:
            return await self._resolve_outcome_contradiction(
                new_record, result,
            )

        # Unknown type — reject conservatively
        logger.error(
            "unknown_contradiction_type",
            type=result.type,
            new_id=new_record.memory_id,
        )
        return False

    async def mark_contradiction(
        self,
        record_a_id: str,
        record_b_id: str,
    ) -> None:
        """[H1] Atomically mark two records as contradicting.

        Delegates to MemoryStore.atomic_mark_contradiction()
        which uses BEGIN EXCLUSIVE.

        Both markers written or neither.
        Asymmetric state is impossible.
        """
        await self._store.atomic_mark_contradiction(record_a_id, record_b_id)

        logger.info(
            "contradiction_marked_symmetric",
            record_a=record_a_id,
            record_b=record_b_id,
        )

    async def supersede(
        self,
        old_record: MemoryRecord,
        new_record: MemoryRecord,
    ) -> None:
        """[C4] Atomically supersede an old record with a new one.

        version is system-generated (R6): old.version + 1.
        old.confidence set to 0.0.
        old.superseded_by set to new.memory_id.

        Delegates to MemoryStore.atomic_supersede() which
        uses BEGIN EXCLUSIVE.
        """
        await self._store.atomic_supersede(
            old_record.memory_id,
            new_record,
        )

        logger.info(
            "record_superseded_by_contradiction",
            old_id=old_record.memory_id,
            new_id=new_record.memory_id,
            new_version=new_record.version,
        )

    def check_temporal_impossibility(
        self,
        new_record: MemoryRecord,
        existing_record: MemoryRecord,
    ) -> ContradictionResult | None:
        """Public wrapper for temporal impossibility check."""
        return self._check_temporal_impossibility(new_record, existing_record)

    # ── Internal Resolution ──────────────────────────────────

    async def _resolve_status_contradiction(
        self,
        new_record: MemoryRecord,
        result: ContradictionResult,
    ) -> bool:
        """Resolve a status contradiction.

        Both records are preserved (historical truth).
        Both get contradiction markers, atomically.

        Steps:
        1. Insert the new record
        2. Atomically mark both records (H1)
        """
        old = result.conflicting_record

        # Step 1: Insert new record
        try:
            await self._store.insert(new_record)
        except Exception as e:
            logger.error(
                "status_contradiction_insert_failed",
                new_id=new_record.memory_id,
                error=str(e),
            )
            return False

        # Step 2: Atomically mark contradiction (H1)
        try:
            await self.mark_contradiction(
                old.memory_id,
                new_record.memory_id,
            )
        except Exception as e:
            # CRITICAL: New record was inserted but markers failed.
            # The record exists without markers — this is a degraded state.
            # Log critical so operators know, but do NOT delete the record
            # (append-only invariant).
            logger.critical(
                "contradiction_marker_failed_after_insert",
                old_id=old.memory_id,
                new_id=new_record.memory_id,
                error=str(e),
            )
            # Record was still inserted — return True
            return True

        logger.info(
            "status_contradiction_resolved",
            old_id=old.memory_id,
            new_id=new_record.memory_id,
            old_status=old.final_status,
            new_status=new_record.final_status,
        )
        return True

    async def _resolve_outcome_contradiction(
        self,
        new_record: MemoryRecord,
        result: ContradictionResult,
    ) -> bool:
        """Resolve an outcome contradiction via supersede.

        New record becomes version N+1.
        Old record gets confidence → 0.0 and superseded_by pointer.

        [R6] Version is auto-incremented: old.version + 1.
        [C4] Both operations happen atomically.
        """
        old = result.conflicting_record

        # Build supersede version
        supersede_record = MemoryRecord(
            memory_id=f"{new_record.memory_id}::v{old.version + 1}",
            version=old.version + 1,
            request_id=new_record.request_id,
            task_id=new_record.task_id,
            task_name=new_record.task_name,
            intent=new_record.intent,
            original_command=new_record.original_command,
            final_status=new_record.final_status,
            execution_summary=new_record.execution_summary,
            structured_outcome=new_record.structured_outcome,
            failure_reason=new_record.failure_reason,
            error_code=new_record.error_code,
            retries=new_record.retries,
            duration_ms=new_record.duration_ms,
            confidence=new_record.confidence,
            confidence_basis=new_record.confidence_basis,
            executed_at=new_record.executed_at,
            trace_source=new_record.trace_source,
            memory_type=MemoryType.CORRECTION.value,
            source_trace_refs=new_record.source_trace_refs,
            supersedes=old.memory_id,
            plan_context=new_record.plan_context,
        )

        try:
            await self.supersede(old, supersede_record)
        except Exception as e:
            logger.error(
                "outcome_contradiction_supersede_failed",
                old_id=old.memory_id,
                new_id=supersede_record.memory_id,
                error=str(e),
            )
            return False

        logger.info(
            "outcome_contradiction_resolved",
            old_id=old.memory_id,
            new_id=supersede_record.memory_id,
            new_version=supersede_record.version,
        )
        return True

    # ── Temporal Impossibility ───────────────────────────────

    @staticmethod
    def _check_temporal_impossibility(
        new_record: MemoryRecord,
        existing_record: MemoryRecord,
    ) -> ContradictionResult | None:
        """Check if a new record creates a temporal impossibility.

        Definition: new.executed_at is BEFORE an existing record
        that already supersedes something in the new record's lineage.

        If existing has a superseded_by pointer AND new executed
        before existing, the timeline is broken.
        """
        if existing_record.superseded_by is not None:
            if new_record.executed_at < existing_record.executed_at:
                return ContradictionResult(
                    type=ContradictionType.TEMPORAL,
                    conflicting_record=existing_record,
                    reason=(
                        f"Temporal impossibility: new record "
                        f"(executed_at={new_record.executed_at.isoformat()}) "
                        f"predates existing record "
                        f"'{existing_record.memory_id}' "
                        f"(executed_at="
                        f"{existing_record.executed_at.isoformat()}) "
                        f"which already has superseded_by="
                        f"'{existing_record.superseded_by}'"
                    ),
                    should_reject=True,
                )

        return None
