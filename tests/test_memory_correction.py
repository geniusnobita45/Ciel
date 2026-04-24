"""
Ciel — Phase 4.6 Tests: Self-Correction Engine

Test groups:
A. Basic correction — version bump, supersede chain
B. Optimistic concurrency — version mismatch rejection
C. Fork prevention — already-superseded rejection [C4]
D. Chain traversal — full correction chain + latest version
E. Confidence — correction gets fresh initial score
F. Edge cases — missing records, double correction
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from memory.confidence import SUPERSEDED_CONFIDENCE
from memory.correction import CorrectionEngine, CorrectionResult
from memory.schemas import MemoryRecord, MemoryType, PlanContext
from memory.store import MemoryStore


# ── Fixed Timestamps ─────────────────────────────────────────

_NOW = datetime(2026, 4, 20, 12, 0, 0, tzinfo=timezone.utc)


# ── Helpers ──────────────────────────────────────────────────

def _make_record(
    memory_id: str,
    request_id: str = "req-001",
    intent: str = "organize_files",
    final_status: str = "success",
    memory_type: str = "episodic",
    version: int = 1,
    superseded_by: str | None = None,
    supersedes: str | None = None,
    plan_context: PlanContext | None = None,
) -> MemoryRecord:
    return MemoryRecord(
        memory_id=memory_id,
        version=version,
        request_id=request_id,
        task_id="t1",
        task_name=intent,
        intent=intent,
        original_command="organize files",
        final_status=final_status,
        execution_summary=f"Status: {final_status}",
        structured_outcome={"files": 42},
        confidence=0.9,
        confidence_basis="full_trace_verified",
        memory_type=memory_type,
        trace_source="state_manager_full",
        executed_at=_NOW,
        superseded_by=superseded_by,
        supersedes=supersedes,
        plan_context=plan_context,
    )


@pytest.fixture
async def store(tmp_path):
    db_path = tmp_path / "test_correction.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
async def engine(store):
    return CorrectionEngine(store)


# ═════════════════════════════════════════════════════════════
# SECTION A — BASIC CORRECTION
# ═════════════════════════════════════════════════════════════


class TestBasicCorrection:
    """Fundamental correction behavior."""

    async def test_correction_accepted(self, engine, store):
        """Simple correction: v1 → v2."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={"error": "disk_full"},
            corrected_summary="Actually failed due to disk full",
            correction_reason="Re-examined logs",
        )

        assert result.accepted is True
        assert result.new_record is not None
        assert result.new_record.version == 2
        assert result.new_record.final_status == "failed"

    async def test_new_record_links_to_old(self, engine, store):
        """New record's supersedes points to old."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        assert result.new_record.supersedes == "mem::1"

    async def test_old_record_superseded_by_new(self, engine, store):
        """Old record's superseded_by points to new."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        old = await store.get("mem::1")
        assert old.superseded_by == result.new_record.memory_id

    async def test_memory_type_is_correction(self, engine, store):
        """New version is always typed as 'correction'."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="success",
            corrected_outcome={"files": 100},
            corrected_summary="Better outcome",
            correction_reason="recount",
        )

        assert result.new_record.memory_type == MemoryType.CORRECTION.value

    async def test_correction_preserves_provenance(self, engine, store):
        """Correction inherits request_id, task_id, intent from original."""
        await store.insert(_make_record("mem::1", intent="clean_temp"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="success",
            corrected_outcome={},
            corrected_summary="ok",
            correction_reason="test",
        )

        assert result.new_record.request_id == "req-001"
        assert result.new_record.task_id == "t1"
        assert result.new_record.intent == "clean_temp"


# ═════════════════════════════════════════════════════════════
# SECTION B — OPTIMISTIC CONCURRENCY
# ═════════════════════════════════════════════════════════════


class TestOptimisticConcurrency:
    """Version mismatch = rejection."""

    async def test_wrong_version_rejected(self, engine, store):
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=2,  # Wrong
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        assert result.accepted is False
        assert "Version mismatch" in result.reason

    async def test_correct_version_accepted(self, engine, store):
        await store.insert(_make_record("mem::1", version=1))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        assert result.accepted is True


# ═════════════════════════════════════════════════════════════
# SECTION C — FORK PREVENTION [C4]
# ═════════════════════════════════════════════════════════════


class TestForkPrevention:
    """Already-superseded records cannot be corrected again."""

    async def test_already_superseded_rejected(self, engine, store):
        """Double correction on same record = fork attempt."""
        await store.insert(_make_record("mem::1"))

        # First correction — succeeds
        result1 = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="first correction",
            correction_reason="test",
        )
        assert result1.accepted is True

        # Second correction on same record — fails (fork)
        result2 = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="timeout",
            corrected_outcome={},
            corrected_summary="second correction",
            correction_reason="test",
        )
        assert result2.accepted is False
        assert "already superseded" in result2.reason
        assert "Fork not allowed" in result2.reason


# ═════════════════════════════════════════════════════════════
# SECTION D — CHAIN TRAVERSAL
# ═════════════════════════════════════════════════════════════


class TestChainTraversal:
    """Full correction chain and latest-version lookup."""

    async def test_get_chain_single_version(self, engine, store):
        """No corrections → chain = [v1]."""
        await store.insert(_make_record("mem::1"))

        chain = await engine.get_correction_chain("mem::1")
        assert len(chain) == 1
        assert chain[0].version == 1

    async def test_get_chain_two_versions(self, engine, store):
        """One correction → chain = [v1, v2]."""
        await store.insert(_make_record("mem::1"))
        await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        chain = await engine.get_correction_chain("mem::1")
        assert len(chain) == 2
        assert chain[0].version == 1
        assert chain[1].version == 2

    async def test_latest_version_no_corrections(self, engine, store):
        """No corrections → latest = v1."""
        await store.insert(_make_record("mem::1"))

        latest = await engine.get_latest_version("mem::1")
        assert latest.version == 1

    async def test_latest_version_after_correction(self, engine, store):
        """After correction → latest = v2."""
        await store.insert(_make_record("mem::1"))
        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        latest = await engine.get_latest_version("mem::1")
        assert latest.version == 2
        assert latest.memory_id == result.new_record.memory_id

    async def test_missing_record_returns_none(self, engine, store):
        """Nonexistent record → None."""
        latest = await engine.get_latest_version("mem::nonexistent")
        assert latest is None

    async def test_missing_record_chain_empty(self, engine, store):
        chain = await engine.get_correction_chain("mem::nonexistent")
        assert chain == []


# ═════════════════════════════════════════════════════════════
# SECTION E — CONFIDENCE
# ═════════════════════════════════════════════════════════════


class TestCorrectionConfidence:
    """Correction records get fresh confidence scores."""

    async def test_correction_has_new_confidence(self, engine, store):
        """Correction gets initial score based on corrected status."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        # Failed + full trace = 0.90
        assert result.new_record.confidence > 0.0
        assert result.new_record.confidence <= 1.0

    async def test_correction_basis_is_user_correction(self, engine, store):
        """Correction records have 'user_correction' confidence_basis."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="success",
            corrected_outcome={},
            corrected_summary="ok",
            correction_reason="test",
        )

        assert result.new_record.confidence_basis == "user_correction"


# ═════════════════════════════════════════════════════════════
# SECTION F — EDGE CASES
# ═════════════════════════════════════════════════════════════


class TestEdgeCases:

    async def test_correct_nonexistent_record(self, engine, store):
        result = await engine.correct(
            memory_id="mem::nope",
            expected_version=1,
            corrected_status="success",
            corrected_outcome={},
            corrected_summary="ok",
            correction_reason="test",
        )
        assert result.accepted is False
        assert "not found" in result.reason

    async def test_correction_retains_executed_at(self, engine, store):
        """Correction inherits executed_at from original (not now)."""
        await store.insert(_make_record("mem::1"))

        result = await engine.correct(
            memory_id="mem::1",
            expected_version=1,
            corrected_status="failed",
            corrected_outcome={},
            corrected_summary="corrected",
            correction_reason="test",
        )

        assert result.new_record.executed_at == _NOW
