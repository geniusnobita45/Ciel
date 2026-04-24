"""
Ciel — Phase 4.0 Tests: Schema + Store Foundation

Tests for:
- MemoryRecord schema validation (status, type, trace_source)
- PlanContext validation
- Memory ID derivation
- MemoryStore CRUD operations
- UNIQUE constraint enforcement (C1)
- Batch atomic writes (R1)
- Integrity check and backup (R2)
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from memory.schemas import (
    ALLOWED_MEMORY_STATUSES,
    FORBIDDEN_MEMORY_STATUSES,
    MemoryQuery,
    MemoryRecord,
    MemoryType,
    PlanContext,
    TraceSource,
    WriteGateDecision,
    derive_memory_id,
    derive_plan_memory_id,
)
from memory.store import (
    DuplicateMemoryError,
    MemoryNotFoundError,
    MemoryStore,
    MemoryStoreUnavailableError,
)


# ── Helpers ──────────────────────────────────────────────────

def _make_record(
    memory_id: str = "mem::req-001::t1",
    request_id: str = "req-001",
    task_id: str = "t1",
    task_name: str = "organize_files",
    intent: str = "organize_files",
    original_command: str = "organize files",
    final_status: str = "success",
    execution_summary: str = "Organized 42 files.",
    structured_outcome: dict | None = None,
    confidence: float = 1.0,
    confidence_basis: str = "full_trace_verified",
    memory_type: str = "episodic",
    trace_source: str = "state_manager_full",
    plan_context: PlanContext | None = None,
    is_plan_level: bool = False,
    version: int = 1,
    supersedes: str | None = None,
    superseded_by: str | None = None,
    stale: bool = False,
    **kwargs,
) -> MemoryRecord:
    return MemoryRecord(
        memory_id=memory_id,
        version=version,
        request_id=request_id,
        task_id=task_id,
        task_name=task_name,
        intent=intent,
        original_command=original_command,
        final_status=final_status,
        execution_summary=execution_summary,
        structured_outcome=structured_outcome or {"files_moved": 42},
        confidence=confidence,
        confidence_basis=confidence_basis,
        memory_type=memory_type,
        trace_source=trace_source,
        executed_at=datetime.now(timezone.utc),
        plan_context=plan_context,
        is_plan_level=is_plan_level,
        supersedes=supersedes,
        superseded_by=superseded_by,
        stale=stale,
        **kwargs,
    )


@pytest.fixture
async def store(tmp_path):
    """Provide a fresh MemoryStore for each test."""
    db_path = tmp_path / "test_memory.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


# ═════════════════════════════════════════════════════════════
# SCHEMA VALIDATION TESTS
# ═════════════════════════════════════════════════════════════


class TestMemoryRecordSchema:
    """Validate that schema rejects invalid data at construction time."""

    def test_valid_record_constructs(self):
        """Standard valid record constructs without error."""
        record = _make_record()
        assert record.memory_id == "mem::req-001::t1"
        assert record.final_status == "success"
        assert record.confidence == 1.0

    @pytest.mark.parametrize("status", list(ALLOWED_MEMORY_STATUSES))
    def test_all_allowed_statuses_accepted(self, status):
        """Every allowed terminal status constructs cleanly."""
        record = _make_record(final_status=status)
        assert record.final_status == status

    @pytest.mark.parametrize("status", list(FORBIDDEN_MEMORY_STATUSES))
    def test_forbidden_statuses_rejected(self, status):
        """Non-terminal and un-normalized statuses are rejected."""
        with pytest.raises(ValueError, match="final_status"):
            _make_record(final_status=status)

    def test_running_status_rejected(self):
        """Explicit check: 'running' NEVER enters memory."""
        with pytest.raises(ValueError):
            _make_record(final_status="running")

    def test_pending_status_rejected(self):
        """Explicit check: 'pending' NEVER enters memory."""
        with pytest.raises(ValueError):
            _make_record(final_status="pending")

    def test_error_status_rejected(self):
        """Explicit check: un-normalized 'error' NEVER enters memory."""
        with pytest.raises(ValueError):
            _make_record(final_status="error")

    def test_permission_denied_status_rejected(self):
        """Explicit check: un-normalized 'permission_denied' rejected."""
        with pytest.raises(ValueError):
            _make_record(final_status="permission_denied")

    def test_retrying_status_rejected(self):
        """Explicit check: 'retrying' NEVER enters memory."""
        with pytest.raises(ValueError):
            _make_record(final_status="retrying")

    def test_valid_memory_types_accepted(self):
        """All defined memory types construct cleanly."""
        for mt in MemoryType:
            record = _make_record(memory_type=mt.value)
            assert record.memory_type == mt.value

    def test_invalid_memory_type_rejected(self):
        """Unknown memory types are rejected."""
        with pytest.raises(ValueError, match="memory_type"):
            _make_record(memory_type="hallucination")

    def test_valid_trace_sources_accepted(self):
        """Both trace source values accepted."""
        for ts in TraceSource:
            record = _make_record(trace_source=ts.value)
            assert record.trace_source == ts.value

    def test_invalid_trace_source_rejected(self):
        """Unknown trace source rejected."""
        with pytest.raises(ValueError, match="trace_source"):
            _make_record(trace_source="guessed")

    def test_confidence_bounds(self):
        """Confidence must be [0.0, 1.0]."""
        _make_record(confidence=0.0)  # ok
        _make_record(confidence=1.0)  # ok
        with pytest.raises(ValueError):
            _make_record(confidence=-0.1)
        with pytest.raises(ValueError):
            _make_record(confidence=1.1)

    def test_version_minimum(self):
        """Version must be >= 1."""
        _make_record(version=1)  # ok
        with pytest.raises(ValueError):
            _make_record(version=0)

    def test_empty_request_id_rejected(self):
        """Empty request_id is rejected."""
        with pytest.raises(ValueError):
            _make_record(request_id="")

    def test_empty_task_id_rejected(self):
        """Empty task_id is rejected."""
        with pytest.raises(ValueError):
            _make_record(task_id="")


class TestPlanContext:
    """Validate PlanContext schema."""

    def test_valid_plan_context(self):
        """Valid plan context constructs."""
        ctx = PlanContext(
            plan_request_id="req-002",
            total_steps=3,
            completed_steps=2,
            plan_status="failed",
        )
        assert ctx.plan_status == "failed"
        assert ctx.total_steps == 3

    def test_invalid_plan_status_rejected(self):
        """Only 'success' and 'failed' allowed."""
        with pytest.raises(ValueError, match="plan_status"):
            PlanContext(
                plan_request_id="req-002",
                total_steps=3,
                completed_steps=2,
                plan_status="partial",
            )

    def test_record_with_plan_context(self):
        """Record with plan context roundtrips correctly."""
        ctx = PlanContext(
            plan_request_id="req-002",
            total_steps=3,
            completed_steps=3,
            plan_status="success",
        )
        record = _make_record(plan_context=ctx)
        assert record.plan_context.plan_request_id == "req-002"

    def test_record_without_plan_context(self):
        """Single-step records have None plan_context."""
        record = _make_record()
        assert record.plan_context is None


class TestMemoryIdDerivation:
    """Verify deterministic memory ID generation."""

    def test_task_memory_id(self):
        assert derive_memory_id("req-1", "t1") == "mem::req-1::t1"

    def test_plan_memory_id(self):
        assert derive_plan_memory_id("req-1") == "mem::req-1::plan"

    def test_different_inputs_different_ids(self):
        a = derive_memory_id("req-1", "t1")
        b = derive_memory_id("req-1", "t2")
        c = derive_memory_id("req-2", "t1")
        assert a != b != c

    def test_deterministic(self):
        """Same inputs → same output every time."""
        ids = [derive_memory_id("r", "t") for _ in range(100)]
        assert len(set(ids)) == 1


class TestWriteGateDecision:
    """Validate WriteGateDecision schema."""

    def test_allowed(self):
        d = WriteGateDecision(allowed=True)
        assert d.allowed is True
        assert d.rejection_reasons == []

    def test_rejected(self):
        d = WriteGateDecision(
            allowed=False,
            rejection_reasons=["task in RUNNING state"],
        )
        assert d.allowed is False
        assert len(d.rejection_reasons) == 1


# ═════════════════════════════════════════════════════════════
# MEMORY STORE TESTS
# ═════════════════════════════════════════════════════════════


class TestStoreInit:
    """Verify store initializes correctly."""

    async def test_store_opens(self, store):
        assert store.is_open

    async def test_store_empty_on_init(self, store):
        count = await store.count()
        assert count == 0

    async def test_integrity_check_ok(self, store):
        result = await store.integrity_check()
        assert result == "ok"


class TestStoreCRUD:
    """Core insert/get/update/query operations."""

    async def test_insert_and_get(self, store):
        record = _make_record()
        await store.insert(record)

        retrieved = await store.get("mem::req-001::t1")
        assert retrieved is not None
        assert retrieved.memory_id == "mem::req-001::t1"
        assert retrieved.final_status == "success"
        assert retrieved.structured_outcome == {"files_moved": 42}
        assert retrieved.confidence == 1.0

    async def test_get_nonexistent_returns_none(self, store):
        result = await store.get("nonexistent")
        assert result is None

    async def test_insert_increments_count(self, store):
        await store.insert(_make_record(memory_id="mem::a::1"))
        await store.insert(_make_record(memory_id="mem::a::2"))
        assert await store.count() == 2

    async def test_exists_true(self, store):
        await store.insert(_make_record())
        assert await store.exists("mem::req-001::t1") is True

    async def test_exists_false(self, store):
        assert await store.exists("nonexistent") is False

    async def test_get_by_request_id(self, store):
        await store.insert(_make_record(
            memory_id="mem::req-x::t1", request_id="req-x", task_id="t1",
        ))
        await store.insert(_make_record(
            memory_id="mem::req-x::t2", request_id="req-x", task_id="t2",
        ))
        await store.insert(_make_record(
            memory_id="mem::req-y::t1", request_id="req-y", task_id="t1",
        ))

        results = await store.get_by_request_id("req-x")
        assert len(results) == 2
        assert all(r.request_id == "req-x" for r in results)

    async def test_update_confidence(self, store):
        await store.insert(_make_record())
        updated = await store.update("mem::req-001::t1", confidence=0.5)
        assert updated.confidence == 0.5
        assert updated.updated_at is not None

    async def test_update_superseded_by(self, store):
        await store.insert(_make_record())
        updated = await store.update(
            "mem::req-001::t1",
            superseded_by="mem::req-001::t1::v2",
        )
        assert updated.superseded_by == "mem::req-001::t1::v2"

    async def test_update_stale(self, store):
        await store.insert(_make_record())
        updated = await store.update("mem::req-001::t1", stale=True)
        assert updated.stale is True

    async def test_update_contradiction_markers(self, store):
        await store.insert(_make_record())
        updated = await store.update(
            "mem::req-001::t1",
            contradiction_markers=["mem::other::t1"],
        )
        assert updated.contradiction_markers == ["mem::other::t1"]

    async def test_update_nonexistent_raises(self, store):
        with pytest.raises(MemoryNotFoundError):
            await store.update("nonexistent", confidence=0.1)


class TestStoreUnique:
    """[C1] Verify UNIQUE constraint on memory_id."""

    async def test_duplicate_insert_rejected(self, store):
        """Inserting same memory_id twice raises DuplicateMemoryError."""
        await store.insert(_make_record())
        with pytest.raises(DuplicateMemoryError):
            await store.insert(_make_record())

    async def test_duplicate_does_not_corrupt_original(self, store):
        """After duplicate rejection, original record is intact."""
        original = _make_record()
        await store.insert(original)

        with pytest.raises(DuplicateMemoryError):
            await store.insert(
                _make_record(execution_summary="Modified version")
            )

        retrieved = await store.get("mem::req-001::t1")
        assert retrieved.execution_summary == "Organized 42 files."

    async def test_different_ids_both_insert(self, store):
        """Different memory_ids insert without conflict."""
        await store.insert(_make_record(memory_id="mem::a::1"))
        await store.insert(_make_record(memory_id="mem::a::2"))
        assert await store.count() == 2


class TestStoreBatch:
    """[R1] Verify atomic batch writes."""

    async def test_batch_insert_all_or_nothing(self, store):
        """All records in batch are written."""
        records = [
            _make_record(memory_id=f"mem::batch::t{i}", task_id=f"t{i}")
            for i in range(5)
        ]
        await store.insert_batch(records)
        assert await store.count() == 5

    async def test_batch_duplicate_rolls_back_all(self, store):
        """If any record in batch has duplicate ID, ALL are rolled back."""
        # Insert one record first
        await store.insert(_make_record(
            memory_id="mem::batch::t2", task_id="t2",
        ))

        # Batch includes a duplicate of the above
        records = [
            _make_record(memory_id="mem::batch::t1", task_id="t1"),
            _make_record(memory_id="mem::batch::t2", task_id="t2"),  # dup
            _make_record(memory_id="mem::batch::t3", task_id="t3"),
        ]

        with pytest.raises(DuplicateMemoryError):
            await store.insert_batch(records)

        # Only the pre-existing record should remain
        assert await store.count() == 1
        assert await store.exists("mem::batch::t1") is False
        assert await store.exists("mem::batch::t3") is False

    async def test_empty_batch_no_error(self, store):
        await store.insert_batch([])
        assert await store.count() == 0


class TestStoreQuery:
    """Verify query filtering."""

    async def test_query_by_intent(self, store):
        await store.insert(_make_record(
            memory_id="mem::a::1", intent="organize",
        ))
        await store.insert(_make_record(
            memory_id="mem::a::2", intent="cleanup",
        ))

        results = await store.query(intent="organize")
        assert len(results) == 1
        assert results[0].intent == "organize"

    async def test_query_by_memory_type(self, store):
        await store.insert(_make_record(
            memory_id="mem::a::1", memory_type="episodic",
        ))
        await store.insert(_make_record(
            memory_id="mem::a::2", memory_type="failure",
            final_status="failed",
        ))

        results = await store.query(memory_type="failure")
        assert len(results) == 1
        assert results[0].memory_type == "failure"

    async def test_query_excludes_stale_by_default(self, store):
        await store.insert(_make_record(memory_id="mem::a::1"))
        await store.insert(_make_record(memory_id="mem::a::2", stale=True))

        results = await store.query()
        assert len(results) == 1

    async def test_query_includes_stale_when_requested(self, store):
        await store.insert(_make_record(memory_id="mem::a::1"))
        await store.insert(_make_record(memory_id="mem::a::2", stale=True))

        results = await store.query(include_stale=True)
        assert len(results) == 2

    async def test_query_excludes_superseded_by_default(self, store):
        await store.insert(_make_record(memory_id="mem::a::1"))
        await store.insert(_make_record(
            memory_id="mem::a::2", superseded_by="mem::a::3",
        ))

        results = await store.query()
        assert len(results) == 1

    async def test_query_min_confidence(self, store):
        await store.insert(_make_record(
            memory_id="mem::a::1", confidence=0.9,
        ))
        await store.insert(_make_record(
            memory_id="mem::a::2", confidence=0.3,
        ))

        results = await store.query(min_confidence=0.5)
        assert len(results) == 1
        assert results[0].confidence == 0.9

    async def test_query_limit(self, store):
        for i in range(10):
            await store.insert(_make_record(
                memory_id=f"mem::a::{i}", task_id=f"t{i}",
            ))

        results = await store.query(limit=3)
        assert len(results) == 3


class TestStorePlanContext:
    """[C3] Verify plan_context roundtripping through SQLite."""

    async def test_plan_context_stored_and_retrieved(self, store):
        ctx = PlanContext(
            plan_request_id="req-multi",
            total_steps=3,
            completed_steps=2,
            plan_status="failed",
        )
        await store.insert(_make_record(
            memory_id="mem::multi::t1",
            plan_context=ctx,
        ))

        retrieved = await store.get("mem::multi::t1")
        assert retrieved.plan_context is not None
        assert retrieved.plan_context.plan_request_id == "req-multi"
        assert retrieved.plan_context.total_steps == 3
        assert retrieved.plan_context.completed_steps == 2
        assert retrieved.plan_context.plan_status == "failed"

    async def test_null_plan_context(self, store):
        await store.insert(_make_record(memory_id="mem::single::t1"))
        retrieved = await store.get("mem::single::t1")
        assert retrieved.plan_context is None


class TestStoreCorrectionChain:
    """Verify correction chain traversal."""

    async def test_chain_traversal(self, store):
        # v1
        await store.insert(_make_record(
            memory_id="mem::r::t1",
            version=1,
            superseded_by="mem::r::t1::v2",
            confidence=0.0,
        ))
        # v2
        await store.insert(_make_record(
            memory_id="mem::r::t1::v2",
            version=2,
            supersedes="mem::r::t1",
            superseded_by="mem::r::t1::v3",
            confidence=0.0,
        ))
        # v3 (current)
        await store.insert(_make_record(
            memory_id="mem::r::t1::v3",
            version=3,
            supersedes="mem::r::t1::v2",
            confidence=1.0,
            memory_type="correction",
        ))

        chain = await store.get_correction_chain("mem::r::t1::v2")
        assert len(chain) == 3
        assert chain[0].memory_id == "mem::r::t1"
        assert chain[1].memory_id == "mem::r::t1::v2"
        assert chain[2].memory_id == "mem::r::t1::v3"

    async def test_single_record_chain(self, store):
        await store.insert(_make_record(memory_id="mem::solo::t1"))
        chain = await store.get_correction_chain("mem::solo::t1")
        assert len(chain) == 1

    async def test_chain_from_any_version(self, store):
        """Chain traversal works from any version in the chain."""
        await store.insert(_make_record(
            memory_id="mem::r::t1", superseded_by="mem::r::t1::v2",
        ))
        await store.insert(_make_record(
            memory_id="mem::r::t1::v2", supersedes="mem::r::t1",
        ))

        # Traverse from v2 — should find v1
        chain = await store.get_correction_chain("mem::r::t1::v2")
        assert len(chain) == 2
        assert chain[0].memory_id == "mem::r::t1"


class TestStoreIntegrity:
    """[R2] Verify integrity and backup behavior."""

    async def test_integrity_check_passes(self, store):
        result = await store.integrity_check()
        assert result == "ok"

    async def test_close_and_reopen(self, tmp_path):
        """Data persists across close/reopen cycles."""
        db_path = tmp_path / "persist_test.db"

        s1 = MemoryStore(db_path)
        await s1.initialize()
        await s1.insert(_make_record(memory_id="mem::persist::t1"))
        await s1.close()

        s2 = MemoryStore(db_path)
        await s2.initialize()
        record = await s2.get("mem::persist::t1")
        assert record is not None
        assert record.memory_id == "mem::persist::t1"
        await s2.close()
