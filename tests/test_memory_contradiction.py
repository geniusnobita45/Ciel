"""
Ciel — Phase 4.2 Tests: Contradiction Engine

CORRUPTION PREVENTION tests come first.
Happy-path tests come second.

Test categories:
A. H1 CRITICAL — Symmetric contradiction markers
B. Status contradiction detection + resolution
C. Outcome contradiction detection + supersede chain
D. Duplicate rejection (C1 via SQLite PRIMARY KEY)
E. Temporal impossibility rejection
F. Supersede chain integrity (C4)
G. Multiple contradictions
H. Contradicted record retrieval compatibility
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from memory.contradiction import (
    ContradictionEngine,
    ContradictionResult,
    ContradictionType,
    _are_different_outcomes,
    _are_opposite_outcomes,
)
from memory.schemas import (
    MemoryRecord,
    MemoryType,
    PlanContext,
    derive_memory_id,
)
from memory.store import (
    DuplicateMemoryError,
    MemoryNotFoundError,
    MemoryStore,
)


# ── Helpers ──────────────────────────────────────────────────

_NOW = datetime.now(timezone.utc)


def _make_record(
    memory_id: str = "mem::req-001::t1",
    request_id: str = "req-001",
    task_id: str = "t1",
    intent: str = "organize_files",
    final_status: str = "success",
    structured_outcome: dict | None = None,
    confidence: float = 1.0,
    memory_type: str = "episodic",
    executed_at: datetime | None = None,
    version: int = 1,
    supersedes: str | None = None,
    superseded_by: str | None = None,
    **kwargs,
) -> MemoryRecord:
    return MemoryRecord(
        memory_id=memory_id,
        version=version,
        request_id=request_id,
        task_id=task_id,
        task_name=intent,
        intent=intent,
        original_command="organize files",
        final_status=final_status,
        execution_summary=f"Task completed with status {final_status}",
        structured_outcome=structured_outcome or {"files_moved": 42},
        confidence=confidence,
        confidence_basis="full_trace_verified",
        memory_type=memory_type,
        trace_source="state_manager_full",
        executed_at=executed_at or _NOW,
        supersedes=supersedes,
        superseded_by=superseded_by,
        **kwargs,
    )


@pytest.fixture
async def store(tmp_path):
    """Provide a fresh MemoryStore."""
    db_path = tmp_path / "test_contradiction.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
async def engine(store):
    """Provide a ContradictionEngine backed by the test store."""
    return ContradictionEngine(store)


# ═════════════════════════════════════════════════════════════
# SECTION A — H1 CRITICAL: SYMMETRIC CONTRADICTION MARKERS
#
# These tests matter most.
# They prove corruption is impossible.
# ═════════════════════════════════════════════════════════════


class TestH1AtomicContradictionMarkers:
    """[H1] Both markers written or neither. Asymmetry is impossible."""

    async def test_symmetric_markers_written(self, engine, store):
        """Both records must list each other as contradictions."""
        rec_a = _make_record(
            memory_id="mem::a::t1", request_id="req-a",
            final_status="success",
        )
        rec_b = _make_record(
            memory_id="mem::b::t1", request_id="req-b",
            final_status="failed", memory_type="failure",
        )
        await store.insert(rec_a)
        await store.insert(rec_b)

        await engine.mark_contradiction("mem::a::t1", "mem::b::t1")

        a = await store.get("mem::a::t1")
        b = await store.get("mem::b::t1")

        # A lists B AND B lists A — symmetric
        assert "mem::b::t1" in a.contradiction_markers
        assert "mem::a::t1" in b.contradiction_markers

    async def test_asymmetric_contradiction_impossible(self, engine, store):
        """After marking, A→B and B→A must BOTH exist. Always."""
        rec_a = _make_record(
            memory_id="mem::x::1", request_id="req-x",
        )
        rec_b = _make_record(
            memory_id="mem::y::1", request_id="req-y",
            final_status="failed", memory_type="failure",
        )
        await store.insert(rec_a)
        await store.insert(rec_b)

        await engine.mark_contradiction("mem::x::1", "mem::y::1")

        a = await store.get("mem::x::1")
        b = await store.get("mem::y::1")

        # BOTH directions exist
        assert "mem::y::1" in a.contradiction_markers
        assert "mem::x::1" in b.contradiction_markers

        # No asymmetry possible — if A→B exists, B→A must exist
        for marker in a.contradiction_markers:
            other = await store.get(marker)
            assert a.memory_id in other.contradiction_markers, (
                f"Asymmetry detected: {a.memory_id} → {marker} "
                f"but {marker} does not list {a.memory_id}"
            )

    async def test_both_or_neither_on_missing_record(self, engine, store):
        """If one record doesn't exist, NEITHER marker is written."""
        rec_a = _make_record(memory_id="mem::exists::1")
        await store.insert(rec_a)

        with pytest.raises(MemoryNotFoundError):
            await engine.mark_contradiction(
                "mem::exists::1", "mem::missing::1",
            )

        # Original record must have NO markers (rollback)
        a = await store.get("mem::exists::1")
        assert a.contradiction_markers == []

    async def test_idempotent_marking(self, engine, store):
        """Marking the same pair twice does not duplicate markers."""
        rec_a = _make_record(
            memory_id="mem::idem::a", request_id="req-idem-a",
        )
        rec_b = _make_record(
            memory_id="mem::idem::b", request_id="req-idem-b",
            final_status="failed", memory_type="failure",
        )
        await store.insert(rec_a)
        await store.insert(rec_b)

        # Mark twice
        await engine.mark_contradiction("mem::idem::a", "mem::idem::b")
        await engine.mark_contradiction("mem::idem::a", "mem::idem::b")

        a = await store.get("mem::idem::a")
        b = await store.get("mem::idem::b")

        # Each should appear exactly once
        assert a.contradiction_markers.count("mem::idem::b") == 1
        assert b.contradiction_markers.count("mem::idem::a") == 1


# ═════════════════════════════════════════════════════════════
# SECTION B — STATUS CONTRADICTION
# ═════════════════════════════════════════════════════════════


class TestStatusContradiction:
    """Same intent + opposite outcomes → both written + marked."""

    async def test_detect_status_contradiction(self, engine, store):
        """success vs failed for same intent → STATUS contradiction."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="failed", memory_type="failure",
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.STATUS
        assert result.conflicting_record.memory_id == "mem::old::t1"

    async def test_resolve_status_contradiction(self, engine, store):
        """Both records preserved with symmetric markers."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="failed", memory_type="failure",
        )

        result = await engine.detect(new)
        written = await engine.resolve(new, result)

        assert written is True
        assert await store.count() == 2

        # Both have contradiction markers
        old_r = await store.get("mem::old::t1")
        new_r = await store.get("mem::new::t1")
        assert "mem::new::t1" in old_r.contradiction_markers
        assert "mem::old::t1" in new_r.contradiction_markers

    async def test_success_vs_timeout_is_status_contradiction(self, engine, store):
        """success vs timeout is a status contradiction."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="timeout", memory_type="failure",
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.STATUS

    async def test_blocked_vs_success_is_not_status_contradiction(
        self, engine, store,
    ):
        """blocked is neutral — never a status contradiction."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="blocked",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="success",
        )

        result = await engine.detect(new)
        assert result.type != ContradictionType.STATUS

    async def test_same_request_not_contradicted(self, engine, store):
        """Records from the same request are never contradictions."""
        old = _make_record(
            memory_id="mem::same::t1", request_id="req-same",
            final_status="success",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::same::t2", request_id="req-same",
            task_id="t2",
            final_status="failed", memory_type="failure",
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.NONE


class TestOppositeOutcomes:
    """Direct unit tests for _are_opposite_outcomes."""

    def test_success_vs_failed(self):
        assert _are_opposite_outcomes("success", "failed") is True

    def test_failed_vs_success(self):
        assert _are_opposite_outcomes("failed", "success") is True

    def test_success_vs_timeout(self):
        assert _are_opposite_outcomes("success", "timeout") is True

    def test_success_vs_success(self):
        assert _are_opposite_outcomes("success", "success") is False

    def test_failed_vs_failed(self):
        assert _are_opposite_outcomes("failed", "failed") is False

    def test_blocked_vs_anything(self):
        assert _are_opposite_outcomes("blocked", "success") is False
        assert _are_opposite_outcomes("blocked", "failed") is False

    def test_skipped_vs_anything(self):
        assert _are_opposite_outcomes("skipped", "success") is False
        assert _are_opposite_outcomes("skipped", "failed") is False


# ═════════════════════════════════════════════════════════════
# SECTION C — OUTCOME CONTRADICTION + SUPERSEDE CHAIN
# ═════════════════════════════════════════════════════════════


class TestOutcomeContradiction:
    """Same intent + both success + different outcomes → supersede."""

    async def test_detect_outcome_contradiction(self, engine, store):
        """Same intent, both success, different structured_outcome."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
            structured_outcome={"files_moved": 42},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="success",
            structured_outcome={"files_moved": 0},
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.OUTCOME
        assert result.conflicting_record.memory_id == "mem::old::t1"

    async def test_resolve_outcome_creates_supersede_chain(
        self, engine, store,
    ):
        """Outcome contradiction → old superseded, new becomes v2."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
            structured_outcome={"files_moved": 42},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="success",
            structured_outcome={"files_moved": 99},
        )

        result = await engine.detect(new)
        written = await engine.resolve(new, result)
        assert written is True

        # Old record: superseded, confidence 0.0
        old_r = await store.get("mem::old::t1")
        assert old_r.superseded_by is not None
        assert old_r.confidence == 0.0

        # New record: version 2, supersedes old
        new_id = old_r.superseded_by
        new_r = await store.get(new_id)
        assert new_r is not None
        assert new_r.version == 2
        assert new_r.supersedes == "mem::old::t1"
        assert new_r.memory_type == "correction"

    async def test_same_outcomes_not_contradict(self, engine, store):
        """Identical structured_outcome → no contradiction."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
            structured_outcome={"files_moved": 42},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="success",
            structured_outcome={"files_moved": 42},
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.NONE


# ═════════════════════════════════════════════════════════════
# SECTION D — DUPLICATE REJECTION (C1)
# ═════════════════════════════════════════════════════════════


class TestDuplicateRejection:
    """[C1] Duplicate memory_id rejected by SQLite PRIMARY KEY."""

    async def test_duplicate_rejected_at_db(self, store):
        """DB catches duplicate — not application logic."""
        rec = _make_record()
        await store.insert(rec)

        with pytest.raises(DuplicateMemoryError):
            await store.insert(rec)

    async def test_duplicate_does_not_corrupt_existing(self, store):
        rec = _make_record()
        await store.insert(rec)

        dup = _make_record()
        with pytest.raises(DuplicateMemoryError):
            await store.insert(dup)

        original = await store.get("mem::req-001::t1")
        assert original.execution_summary == rec.execution_summary


# ═════════════════════════════════════════════════════════════
# SECTION E — TEMPORAL IMPOSSIBILITY
# ═════════════════════════════════════════════════════════════


class TestTemporalImpossibility:
    """New record predates an existing superseding record → REJECT."""

    async def test_temporal_impossibility_detected(self, engine, store):
        """New executed_at < existing executed_at when existing
        already has superseded_by → temporal impossibility."""
        # Existing record already has superseded_by
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
            executed_at=_NOW,
            superseded_by="mem::old::t1::v2",
        )
        await store.insert(old)

        # New record executed BEFORE old — time is broken
        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="success",
            executed_at=_NOW - timedelta(hours=2),
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.TEMPORAL
        assert result.should_reject is True

    async def test_temporal_impossibility_rejected(self, engine, store):
        """Resolve returns False for temporal impossibility."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            executed_at=_NOW,
            superseded_by="mem::old::t1::v2",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            executed_at=_NOW - timedelta(hours=2),
        )

        result = await engine.detect(new)
        written = await engine.resolve(new, result)
        assert written is False

    def test_temporal_check_no_supersede(self):
        """Record without superseded_by → no temporal issue."""
        old = _make_record(
            memory_id="mem::old::t1",
            executed_at=_NOW,
        )
        new = _make_record(
            memory_id="mem::new::t1",
            executed_at=_NOW - timedelta(hours=2),
        )

        engine = ContradictionEngine.__new__(ContradictionEngine)
        result = engine.check_temporal_impossibility(new, old)
        assert result is None


# ═════════════════════════════════════════════════════════════
# SECTION F — SUPERSEDE CHAIN INTEGRITY (C4)
# ═════════════════════════════════════════════════════════════


class TestSupersedeChainIntegrity:
    """[C4] Supersede chains are fork-safe and auditable."""

    async def test_old_confidence_becomes_zero(self, engine, store):
        """Superseded record has confidence = 0.0."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            confidence=1.0,
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            structured_outcome={"a": 2},
        )

        result = await engine.detect(new)
        await engine.resolve(new, result)

        old_r = await store.get("mem::old::t1")
        assert old_r.confidence == 0.0

    async def test_superseded_by_valid(self, engine, store):
        """Old record has valid superseded_by pointer."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            structured_outcome={"a": 2},
        )

        result = await engine.detect(new)
        await engine.resolve(new, result)

        old_r = await store.get("mem::old::t1")
        assert old_r.superseded_by is not None

        # New record exists at the superseded_by location
        new_r = await store.get(old_r.superseded_by)
        assert new_r is not None

    async def test_supersedes_valid(self, engine, store):
        """New record has valid supersedes pointer back to old."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            structured_outcome={"a": 2},
        )

        result = await engine.detect(new)
        await engine.resolve(new, result)

        old_r = await store.get("mem::old::t1")
        new_r = await store.get(old_r.superseded_by)
        assert new_r.supersedes == "mem::old::t1"

    async def test_version_auto_incremented(self, engine, store):
        """[R6] Version is old.version + 1, never user-supplied."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            version=1,
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            version=1,  # user supplies 1, system must compute 2
            structured_outcome={"a": 2},
        )

        result = await engine.detect(new)
        await engine.resolve(new, result)

        old_r = await store.get("mem::old::t1")
        new_r = await store.get(old_r.superseded_by)
        assert new_r.version == 2  # System-generated, not user-supplied

    async def test_supersede_chain_traversal(self, engine, store):
        """Full correction chain is traversable after supersede."""
        # v1
        v1 = _make_record(
            memory_id="mem::chain::t1", request_id="req-chain-1",
            structured_outcome={"files": 10},
        )
        await store.insert(v1)

        # v2 supersedes v1
        v2 = _make_record(
            memory_id="mem::chain::t1::v2", request_id="req-chain-2",
            structured_outcome={"files": 20},
        )
        result = await engine.detect(v2)
        await engine.resolve(v2, result)

        # Traverse chain from v1
        chain = await store.get_correction_chain("mem::chain::t1")
        assert len(chain) == 2
        assert chain[0].memory_id == "mem::chain::t1"
        assert chain[1].supersedes == "mem::chain::t1"

    async def test_old_record_not_deleted(self, engine, store):
        """Append-only: superseded record is never deleted."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            structured_outcome={"a": 2},
        )

        result = await engine.detect(new)
        await engine.resolve(new, result)

        old_r = await store.get("mem::old::t1")
        assert old_r is not None  # Still exists


# ═════════════════════════════════════════════════════════════
# SECTION G — MULTIPLE CONTRADICTIONS
# ═════════════════════════════════════════════════════════════


class TestMultipleContradictions:
    """One record can contradict multiple others."""

    async def test_one_contradicts_many(self, engine, store):
        """Record C contradicts both A and B."""
        rec_a = _make_record(
            memory_id="mem::a::t1", request_id="req-a",
            final_status="success",
        )
        rec_b = _make_record(
            memory_id="mem::b::t1", request_id="req-b",
            final_status="success",
        )
        await store.insert(rec_a)
        await store.insert(rec_b)

        # Mark A ↔ C
        rec_c = _make_record(
            memory_id="mem::c::t1", request_id="req-c",
            final_status="failed", memory_type="failure",
        )
        await store.insert(rec_c)

        await engine.mark_contradiction("mem::a::t1", "mem::c::t1")
        await engine.mark_contradiction("mem::b::t1", "mem::c::t1")

        c = await store.get("mem::c::t1")
        assert "mem::a::t1" in c.contradiction_markers
        assert "mem::b::t1" in c.contradiction_markers
        assert len(c.contradiction_markers) == 2

        # Verify symmetry for both
        a = await store.get("mem::a::t1")
        b = await store.get("mem::b::t1")
        assert "mem::c::t1" in a.contradiction_markers
        assert "mem::c::t1" in b.contradiction_markers


# ═════════════════════════════════════════════════════════════
# SECTION H — RETRIEVAL COMPATIBILITY
# ═════════════════════════════════════════════════════════════


class TestRetrievalCompatibility:
    """Contradiction markers are preserved through queries."""

    async def test_query_returns_markers(self, engine, store):
        """Queried records include contradiction_markers."""
        rec_a = _make_record(
            memory_id="mem::a::t1", request_id="req-a",
            final_status="success",
        )
        rec_b = _make_record(
            memory_id="mem::b::t1", request_id="req-b",
            final_status="failed", memory_type="failure",
        )
        await store.insert(rec_a)
        await store.insert(rec_b)

        await engine.mark_contradiction("mem::a::t1", "mem::b::t1")

        # Query by intent — markers should be present
        results = await store.query(intent="organize_files")
        for r in results:
            if r.memory_id == "mem::a::t1":
                assert "mem::b::t1" in r.contradiction_markers
            elif r.memory_id == "mem::b::t1":
                assert "mem::a::t1" in r.contradiction_markers

    async def test_superseded_excluded_by_default(self, engine, store):
        """Default query excludes superseded records."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            structured_outcome={"a": 2},
        )
        result = await engine.detect(new)
        await engine.resolve(new, result)

        # Default query should only return the new version
        results = await store.query(intent="organize_files")
        active_ids = [r.memory_id for r in results]
        assert "mem::old::t1" not in active_ids

    async def test_superseded_included_when_requested(self, engine, store):
        """include_superseded=True returns old versions too."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            structured_outcome={"a": 1},
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            structured_outcome={"a": 2},
        )
        result = await engine.detect(new)
        await engine.resolve(new, result)

        # Query with include_superseded
        results = await store.query(
            intent="organize_files",
            include_superseded=True,
            min_confidence=0.0,
        )
        ids = [r.memory_id for r in results]
        assert "mem::old::t1" in ids


# ═════════════════════════════════════════════════════════════
# SECTION I — WINDOW BOUNDARY
# ═════════════════════════════════════════════════════════════


class TestContradictionWindow:
    """Contradictions only detected within 24-hour window."""

    async def test_outside_window_not_detected(self, engine, store):
        """Records > 24h apart are not contradictions."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
            executed_at=_NOW - timedelta(hours=48),
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="failed", memory_type="failure",
            executed_at=_NOW,
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.NONE

    async def test_within_window_detected(self, engine, store):
        """Records < 24h apart are checked for contradictions."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            final_status="success",
            executed_at=_NOW - timedelta(hours=1),
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            final_status="failed", memory_type="failure",
            executed_at=_NOW,
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.STATUS


# ═════════════════════════════════════════════════════════════
# SECTION J — NO CONTRADICTION CASES
# ═════════════════════════════════════════════════════════════


class TestNoContradiction:
    """Cases that should NOT trigger contradictions."""

    async def test_no_existing_records(self, engine, store):
        """Empty store → no contradiction."""
        new = _make_record()
        result = await engine.detect(new)
        assert result.type == ContradictionType.NONE

    async def test_different_intent(self, engine, store):
        """Different intents are never contradictions."""
        old = _make_record(
            memory_id="mem::old::t1", request_id="req-old",
            intent="organize_files",
            final_status="success",
        )
        await store.insert(old)

        new = _make_record(
            memory_id="mem::new::t1", request_id="req-new",
            intent="cleanup_temp",
            final_status="failed", memory_type="failure",
        )

        result = await engine.detect(new)
        assert result.type == ContradictionType.NONE

    async def test_resolve_none_returns_true(self, engine):
        """Resolving NONE contradiction → True (normal write)."""
        result = ContradictionResult(type=ContradictionType.NONE)
        rec = _make_record()
        written = await engine.resolve(rec, result)
        assert written is True
