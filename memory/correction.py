"""
Ciel — Self-Correction Engine (C4-Compliant)

Handles correction of existing memory records via
supersede chains. A correction NEVER modifies the
original record — it creates a NEW version and
atomically links them.

Key invariant: supersede chains are fork-free.
A record can only be superseded ONCE. [C4]

Optimistic concurrency: the caller must supply the
expected current version. If it doesn't match,
the correction is rejected (no silent overwrites).

Phase 4.0.2 compliance:
- [C4] Atomic supersede (BEGIN EXCLUSIVE)
- [R6] Auto-versioning (never user-supplied)
- No stale-record resurrection through confidence recovery
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from architecture.guard import ConstitutionalGuard
from memory.confidence import ConfidenceEngine, SUPERSEDED_CONFIDENCE
from memory.schemas import MemoryRecord, MemoryType, derive_memory_id
from memory.store import MemoryStore
from utils.logger import get_logger

logger = get_logger("memory.correction")


# ── Correction Result ────────────────────────────────────────

@dataclass(frozen=True)
class CorrectionResult:
    """Result of a correction attempt."""

    accepted: bool
    reason: str
    new_record: MemoryRecord | None = None
    old_record: MemoryRecord | None = None


# ── Correction Engine ────────────────────────────────────────

class CorrectionEngine:
    """Manages memory corrections via supersede chains.

    INVARIANTS:
    - Original record is NEVER physically modified (append-only)
    - New version gets auto-incremented version number [R6]
    - Supersede link is atomic [C4]
    - Fork-free: already-superseded records cannot be re-superseded
    - Optimistic concurrency via expected_version
    """

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    async def correct(
        self,
        *,
        memory_id: str,
        expected_version: int,
        corrected_status: str,
        corrected_outcome: dict[str, Any],
        corrected_summary: str,
        correction_reason: str,
    ) -> CorrectionResult:
        """Apply a correction to an existing memory record.

        Creates a new version that supersedes the original.
        The original is atomically marked as superseded.

        Parameters:
            memory_id: ID of the record to correct.
            expected_version: Optimistic concurrency guard.
            corrected_status: New terminal status.
            corrected_outcome: New structured outcome.
            corrected_summary: New execution summary.
            correction_reason: Why the correction was applied.

        Returns:
            CorrectionResult with success/failure details.
        """
        # 1. Fetch current record
        current = await self._store.get(memory_id)

        if current is None:
            logger.warning(
                "correction_rejected_not_found",
                memory_id=memory_id,
            )
            return CorrectionResult(
                accepted=False,
                reason=f"Record '{memory_id}' not found.",
            )

        # 2. Optimistic concurrency check
        if current.version != expected_version:
            logger.warning(
                "correction_rejected_version_mismatch",
                memory_id=memory_id,
                expected=expected_version,
                actual=current.version,
            )
            return CorrectionResult(
                accepted=False,
                reason=(
                    f"Version mismatch: expected {expected_version}, "
                    f"actual {current.version}. Record may have been "
                    f"corrected by another process."
                ),
                old_record=current,
            )

        # 3. Fork prevention: already superseded?
        if current.superseded_by is not None:
            logger.warning(
                "correction_rejected_already_superseded",
                memory_id=memory_id,
                superseded_by=current.superseded_by,
            )
            return CorrectionResult(
                accepted=False,
                reason=(
                    f"Record '{memory_id}' already superseded by "
                    f"'{current.superseded_by}'. Fork not allowed. [C4]"
                ),
                old_record=current,
            )

        # 4. Build new version
        new_version = current.version + 1
        new_memory_id = f"{memory_id}::v{new_version}"

        # Compute initial confidence for the correction
        initial_conf = ConfidenceEngine.initial_score(
            corrected_status,
            current.trace_source,
            plan_status=(
                current.plan_context.plan_status
                if current.plan_context
                else None
            ),
        )

        now = datetime.now(timezone.utc)

        new_record = MemoryRecord(
            memory_id=new_memory_id,
            version=new_version,
            request_id=current.request_id,
            task_id=current.task_id,
            task_name=current.task_name,
            intent=current.intent,
            original_command=current.original_command,
            final_status=corrected_status,
            execution_summary=corrected_summary,
            structured_outcome=corrected_outcome,
            failure_reason=(
                correction_reason if corrected_status != "success" else None
            ),
            error_code=current.error_code,
            retries=current.retries,
            duration_ms=current.duration_ms,
            confidence=initial_conf.confidence,
            confidence_basis="user_correction",
            memory_type=MemoryType.CORRECTION.value,
            trace_source=current.trace_source,
            source_trace_refs=current.source_trace_refs,
            executed_at=current.executed_at,
            created_at=now,
            supersedes=memory_id,
            plan_context=current.plan_context,
            is_plan_level=current.is_plan_level,
        )

        # 5. Constitutional guard: assert no fork [C4/INV-11]
        ConstitutionalGuard.assert_no_fork(current.superseded_by, memory_id)

        # 6. Atomic supersede [C4]
        try:
            await self._store.atomic_supersede(
                old_record_id=memory_id,
                new_record=new_record,
            )
        except Exception as e:
            logger.error(
                "correction_atomic_supersede_failed",
                memory_id=memory_id,
                error=str(e),
            )
            return CorrectionResult(
                accepted=False,
                reason=f"Atomic supersede failed: {e}",
                old_record=current,
            )

        logger.info(
            "correction_applied",
            old_id=memory_id,
            new_id=new_memory_id,
            old_version=current.version,
            new_version=new_version,
            corrected_status=corrected_status,
        )

        return CorrectionResult(
            accepted=True,
            reason=f"Correction v{new_version} applied successfully.",
            new_record=new_record,
            old_record=current,
        )

    async def get_correction_chain(
        self,
        memory_id: str,
    ) -> list[MemoryRecord]:
        """Get the full correction chain for a memory record.

        Returns all versions in order: [v1, v2, ..., vN]
        where v1 is the original and vN is the latest.
        """
        chain: list[MemoryRecord] = []
        current_id: str | None = memory_id

        # Walk backward to find the original (v1)
        while current_id is not None:
            record = await self._store.get(current_id)
            if record is None:
                break
            chain.insert(0, record)
            current_id = record.supersedes

        # If we started at an intermediate version, also walk forward
        if chain:
            current = chain[-1]
            while current.superseded_by is not None:
                next_record = await self._store.get(current.superseded_by)
                if next_record is None:
                    break
                chain.append(next_record)
                current = next_record

        return chain

    async def get_latest_version(
        self,
        memory_id: str,
    ) -> MemoryRecord | None:
        """Get the latest (most current) version of a record.

        Follows superseded_by chain to the end.
        """
        record = await self._store.get(memory_id)
        if record is None:
            return None

        while record.superseded_by is not None:
            next_record = await self._store.get(record.superseded_by)
            if next_record is None:
                break
            record = next_record

        return record
