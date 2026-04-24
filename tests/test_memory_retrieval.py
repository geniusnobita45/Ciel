"""
Ciel — Phase 4.4 Tests: Retrieval Engine + Failure Memory

Test groups:
A. Basic retrieval + ranking
B. Failure memory retrieval (H3 compliance)
C. Plan context filtering (C3 compliance)
D. Confidence recomputation at query time (H2 — no write-back)
E. Contradiction awareness in retrieval
F. Failure pattern detection
G. Request-level retrieval
H. Relevance scoring
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from memory.confidence import (
    DAILY_DECAY_RATE,
    DECAY_FLOOR,
    SUPERSEDED_CONFIDENCE,
)
from memory.retrieval import (
    RetrievalEngine,
    RetrievalResponse,
    RetrievalResult,
    _compute_relevance,
    _FAILED_PLAN_PENALTY,
)
from memory.confidence import ConfidenceEngine
from memory.schemas import (
    MemoryRecord,
    MemoryType,
    PlanContext,
    derive_memory_id,
)
from memory.store import MemoryStore


# ── Fixed Timestamps ─────────────────────────────────────────

_NOW = datetime(2026, 4, 20, 12, 0, 0, tzinfo=timezone.utc)
_1H_AGO = _NOW - timedelta(hours=1)
_24H_AGO = _NOW - timedelta(hours=24)
_7D_AGO = _NOW - timedelta(days=7)
_30D_AGO = _NOW - timedelta(days=30)
_90D_AGO = _NOW - timedelta(days=90)


# ── Helpers ──────────────────────────────────────────────────

def _make_record(
    memory_id: str,
    request_id: str = "req-001",
    intent: str = "organize_files",
    final_status: str = "success",
    structured_outcome: dict | None = None,
    confidence: float = 0.9,
    memory_type: str = "episodic",
    executed_at: datetime | None = None,
    plan_context: PlanContext | None = None,
    superseded_by: str | None = None,
    contradiction_markers: list[str] | None = None,
    failure_reason: str | None = None,
    trace_source: str = "state_manager_full",
) -> MemoryRecord:
    return MemoryRecord(
        memory_id=memory_id,
        request_id=request_id,
        task_id="t1",
        task_name=intent,
        intent=intent,
        original_command="organize files",
        final_status=final_status,
        execution_summary=f"Status: {final_status}",
        structured_outcome=structured_outcome or {"files": 42},
        confidence=confidence,
        confidence_basis="full_trace_verified",
        memory_type=memory_type,
        trace_source=trace_source,
        executed_at=executed_at or _NOW,
        plan_context=plan_context,
        superseded_by=superseded_by,
        contradiction_markers=contradiction_markers or [],
        failure_reason=failure_reason,
    )


@pytest.fixture
async def store(tmp_path):
    db_path = tmp_path / "test_retrieval.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
async def engine(store):
    return RetrievalEngine(store)


# ═════════════════════════════════════════════════════════════
# SECTION A — BASIC RETRIEVAL + RANKING
# ═════════════════════════════════════════════════════════════


class TestBasicRetrieval:
    """Basic retrieval, filtering, ranking."""

    async def test_empty_store_returns_empty(self, engine):
        response = await engine.retrieve(intent="anything", now=_NOW)
        assert response.total_found == 0
        assert response.results == []

    async def test_retrieve_by_intent(self, engine, store):
        r1 = _make_record("mem::1", intent="organize_files")
        r2 = _make_record("mem::2", request_id="req-002", intent="clean_temp")
        await store.insert(r1)
        await store.insert(r2)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.total_found == 1
        assert response.results[0].record.intent == "organize_files"

    async def test_newer_ranked_higher(self, engine, store):
        old = _make_record("mem::old", request_id="req-old",
                           executed_at=_30D_AGO)
        new = _make_record("mem::new", request_id="req-new",
                           executed_at=_1H_AGO)
        await store.insert(old)
        await store.insert(new)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert len(response.results) == 2
        assert response.results[0].record.memory_id == "mem::new"

    async def test_higher_confidence_ranked_higher(self, engine, store):
        # Recomputation uses final_status + trace_source, so we
        # differentiate via contradiction markers which penalize confidence.
        low = _make_record("mem::low", request_id="req-low",
                           executed_at=_1H_AGO,
                           contradiction_markers=["mem::phantom1", "mem::phantom2"])
        high = _make_record("mem::high", request_id="req-high",
                            executed_at=_1H_AGO)
        await store.insert(low)
        await store.insert(high)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.results[0].record.memory_id == "mem::high"

    async def test_limit_respected(self, engine, store):
        for i in range(10):
            r = _make_record(f"mem::{i}", request_id=f"req-{i}")
            await store.insert(r)

        response = await engine.retrieve(
            intent="organize_files", now=_NOW, limit=3,
        )
        assert len(response.results) == 3

    async def test_min_confidence_filter(self, engine, store):
        low = _make_record("mem::low", request_id="req-low",
                           confidence=0.1, executed_at=_1H_AGO)
        high = _make_record("mem::high", request_id="req-high",
                            confidence=0.9, executed_at=_1H_AGO)
        await store.insert(low)
        await store.insert(high)

        response = await engine.retrieve(
            intent="organize_files", min_confidence=0.5, now=_NOW,
        )
        assert all(
            r.confidence_recomputed.confidence >= 0.5
            for r in response.results
        )


# ═════════════════════════════════════════════════════════════
# SECTION B — FAILURE MEMORY RETRIEVAL (H3)
# ═════════════════════════════════════════════════════════════


class TestFailureMemory:
    """Failure memories correctly typed and queryable."""

    async def test_retrieve_failures_only(self, engine, store):
        success = _make_record("mem::s", request_id="req-s",
                               final_status="success",
                               memory_type="episodic")
        failure = _make_record("mem::f", request_id="req-f",
                                final_status="failed",
                                memory_type="failure",
                                failure_reason="FileNotFoundError")
        await store.insert(success)
        await store.insert(failure)

        failures = await engine.retrieve_failures("organize_files", now=_NOW)
        assert len(failures) == 1
        assert failures[0].record.final_status == "failed"

    async def test_blocked_not_in_failure_results(self, engine, store):
        blocked = _make_record("mem::b", request_id="req-b",
                                final_status="blocked",
                                memory_type="episodic")
        await store.insert(blocked)

        failures = await engine.retrieve_failures("organize_files", now=_NOW)
        assert len(failures) == 0

    async def test_timeout_in_failure_results(self, engine, store):
        timeout = _make_record("mem::t", request_id="req-t",
                                final_status="timeout",
                                memory_type="failure")
        await store.insert(timeout)

        failures = await engine.retrieve_failures("organize_files", now=_NOW)
        assert len(failures) == 1
        assert failures[0].record.final_status == "timeout"

    async def test_has_failures_flag(self, engine, store):
        failure = _make_record("mem::f", request_id="req-f",
                                final_status="failed",
                                memory_type="failure")
        await store.insert(failure)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.has_failures is True

    async def test_no_failures_flag(self, engine, store):
        success = _make_record("mem::s", request_id="req-s")
        await store.insert(success)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.has_failures is False


# ═════════════════════════════════════════════════════════════
# SECTION C — PLAN CONTEXT FILTERING (C3)
# ═════════════════════════════════════════════════════════════


class TestPlanContextFiltering:
    """[C3] Success in failed plan is penalized."""

    async def test_success_in_failed_plan_ranked_lower(self, engine, store):
        """Success in failed plan ranked below standalone success."""
        standalone = _make_record(
            "mem::standalone", request_id="req-standalone",
            final_status="success",
            executed_at=_1H_AGO,
        )
        plan_success = _make_record(
            "mem::plan", request_id="req-plan",
            final_status="success",
            executed_at=_1H_AGO,
            plan_context=PlanContext(
                plan_request_id="req-plan",
                total_steps=3,
                completed_steps=1,
                plan_status="failed",
            ),
        )
        await store.insert(standalone)
        await store.insert(plan_success)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert len(response.results) == 2
        # Standalone should rank higher
        assert response.results[0].record.memory_id == "mem::standalone"

    async def test_failed_plan_flag_detected(self, engine, store):
        plan_success = _make_record(
            "mem::plan", request_id="req-plan",
            plan_context=PlanContext(
                plan_request_id="req-plan",
                total_steps=2,
                completed_steps=1,
                plan_status="failed",
            ),
        )
        await store.insert(plan_success)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.results[0].is_from_failed_plan is True

    async def test_successful_plan_no_penalty(self, engine, store):
        plan_success = _make_record(
            "mem::plan", request_id="req-plan",
            plan_context=PlanContext(
                plan_request_id="req-plan",
                total_steps=2,
                completed_steps=2,
                plan_status="success",
            ),
        )
        await store.insert(plan_success)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.results[0].is_from_failed_plan is False

    async def test_no_plan_context_no_flag(self, engine, store):
        standalone = _make_record("mem::s", request_id="req-s")
        await store.insert(standalone)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.results[0].is_from_failed_plan is False


# ═════════════════════════════════════════════════════════════
# SECTION D — CONFIDENCE RECOMPUTATION AT QUERY TIME (H2)
# ═════════════════════════════════════════════════════════════


class TestConfidenceRecomputation:
    """[H2] Confidence recomputed at query but NEVER persisted."""

    async def test_recomputed_confidence_differs(self, engine, store):
        """30-day-old record → recomputed confidence < stored."""
        old = _make_record(
            "mem::old", request_id="req-old",
            confidence=1.0,
            executed_at=_30D_AGO,
        )
        await store.insert(old)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        result = response.results[0]

        # Recomputed should reflect decay
        assert result.confidence_recomputed.confidence < 1.0
        # But stored confidence unchanged
        stored = await store.get("mem::old")
        assert stored.confidence == 1.0  # NOT modified

    async def test_retrieval_never_writes_back(self, engine, store):
        """Prove retrieval doesn't touch the database."""
        rec = _make_record("mem::r", request_id="req-r",
                            confidence=0.9, executed_at=_7D_AGO)
        await store.insert(rec)

        # Retrieve multiple times
        for _ in range(10):
            await engine.retrieve(intent="organize_files", now=_NOW)

        # Stored confidence unchanged
        stored = await store.get("mem::r")
        assert stored.confidence == 0.9

    async def test_superseded_recomputed_low(self, engine, store):
        """Superseded record → recomputed confidence near zero."""
        superseded = _make_record(
            "mem::old", request_id="req-old",
            confidence=1.0,
            superseded_by="mem::new",
            executed_at=_1H_AGO,
        )
        await store.insert(superseded)

        response = await engine.retrieve(
            intent="organize_files",
            include_superseded=True,
            min_confidence=0.0,
            now=_NOW,
        )
        found = [
            r for r in response.results
            if r.record.memory_id == "mem::old"
        ]
        if found:
            assert found[0].confidence_recomputed.confidence <= SUPERSEDED_CONFIDENCE


# ═════════════════════════════════════════════════════════════
# SECTION E — CONTRADICTION AWARENESS
# ═════════════════════════════════════════════════════════════


class TestContradictionAwareness:
    """Retrieval flags and returns contradiction data."""

    async def test_contradicted_record_flagged(self, engine, store):
        rec = _make_record(
            "mem::a", request_id="req-a",
            contradiction_markers=["mem::b"],
        )
        await store.insert(rec)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.has_contradictions is True
        assert response.results[0].is_contradicted is True

    async def test_no_contradiction_flag(self, engine, store):
        rec = _make_record("mem::a", request_id="req-a")
        await store.insert(rec)

        response = await engine.retrieve(intent="organize_files", now=_NOW)
        assert response.has_contradictions is False
        assert response.results[0].is_contradicted is False

    async def test_get_contradictions_for_record(self, engine, store):
        rec_a = _make_record("mem::a", request_id="req-a",
                              contradiction_markers=["mem::b"])
        rec_b = _make_record("mem::b", request_id="req-b",
                              final_status="failed", memory_type="failure",
                              contradiction_markers=["mem::a"])
        await store.insert(rec_a)
        await store.insert(rec_b)

        contradicting = await engine.get_contradictions_for("mem::a")
        assert len(contradicting) == 1
        assert contradicting[0].memory_id == "mem::b"

    async def test_no_contradictions_returns_empty(self, engine, store):
        rec = _make_record("mem::a", request_id="req-a")
        await store.insert(rec)

        contradicting = await engine.get_contradictions_for("mem::a")
        assert contradicting == []

    async def test_missing_record_returns_empty(self, engine, store):
        contradicting = await engine.get_contradictions_for("mem::nonexistent")
        assert contradicting == []


# ═════════════════════════════════════════════════════════════
# SECTION F — FAILURE PATTERN DETECTION
# ═════════════════════════════════════════════════════════════


class TestFailurePatternDetection:
    """Detect recurring failure patterns."""

    async def test_no_failures_returns_none(self, engine, store):
        rec = _make_record("mem::s", request_id="req-s")
        await store.insert(rec)

        pattern = await engine.detect_failure_pattern(
            "organize_files", now=_NOW,
        )
        assert pattern is None

    async def test_single_failure_detected(self, engine, store):
        failure = _make_record(
            "mem::f", request_id="req-f",
            final_status="failed", memory_type="failure",
            failure_reason="FileNotFoundError",
            executed_at=_1H_AGO,
        )
        await store.insert(failure)

        pattern = await engine.detect_failure_pattern(
            "organize_files", now=_NOW,
        )
        assert pattern is not None
        assert pattern.failure_count == 1
        assert "FileNotFoundError" in pattern.failure_reasons

    async def test_multiple_failures_escalate(self, engine, store):
        for i in range(4):
            f = _make_record(
                f"mem::f{i}", request_id=f"req-f{i}",
                final_status="failed", memory_type="failure",
                failure_reason=f"Error_{i}",
                executed_at=_NOW - timedelta(hours=i),
            )
            await store.insert(f)

        pattern = await engine.detect_failure_pattern(
            "organize_files", now=_NOW,
        )
        assert pattern.failure_count == 4
        assert "CAUTION" in pattern.recommendation

    async def test_recent_success_changes_recommendation(self, engine, store):
        failure = _make_record(
            "mem::f", request_id="req-f",
            final_status="failed", memory_type="failure",
            executed_at=_24H_AGO + timedelta(hours=1),
        )
        success = _make_record(
            "mem::s", request_id="req-s",
            final_status="success",
            executed_at=_1H_AGO,
        )
        await store.insert(failure)
        await store.insert(success)

        pattern = await engine.detect_failure_pattern(
            "organize_files", now=_NOW,
        )
        assert pattern.has_recent_success is True
        assert "resolved" in pattern.recommendation

    async def test_outside_window_not_counted(self, engine, store):
        old_failure = _make_record(
            "mem::old", request_id="req-old",
            final_status="failed", memory_type="failure",
            executed_at=_NOW - timedelta(hours=48),
        )
        await store.insert(old_failure)

        pattern = await engine.detect_failure_pattern(
            "organize_files", window_hours=24, now=_NOW,
        )
        assert pattern is None


# ═════════════════════════════════════════════════════════════
# SECTION G — REQUEST-LEVEL RETRIEVAL
# ═════════════════════════════════════════════════════════════


class TestRequestRetrieval:
    """Retrieve all memories from a specific request."""

    async def test_retrieve_by_request(self, engine, store):
        r1 = _make_record("mem::r1", request_id="req-x",
                           intent="task_a")
        r2 = _make_record("mem::r2", request_id="req-x",
                           intent="task_b")
        r3 = _make_record("mem::r3", request_id="req-y",
                           intent="task_c")
        await store.insert(r1)
        await store.insert(r2)
        await store.insert(r3)

        results = await engine.retrieve_by_request("req-x")
        assert len(results) == 2
        ids = {r.record.request_id for r in results}
        assert ids == {"req-x"}

    async def test_empty_request_returns_empty(self, engine, store):
        results = await engine.retrieve_by_request("nonexistent")
        assert results == []


# ═════════════════════════════════════════════════════════════
# SECTION H — RELEVANCE SCORING
# ═════════════════════════════════════════════════════════════


class TestRelevanceScoring:
    """Relevance = 60% confidence + 30% freshness + 10% type."""

    def test_relevance_bounded(self):
        """Relevance score always in [0.0, 1.0]."""
        rec = _make_record("mem::test")
        recomputed = ConfidenceEngine.initial_score(
            "success", "state_manager_full",
        )
        relevance = _compute_relevance(rec, recomputed, _NOW)
        assert 0.0 <= relevance <= 1.0

    def test_fresh_higher_than_old(self):
        fresh = _make_record("mem::fresh", executed_at=_1H_AGO)
        old = _make_record("mem::old", executed_at=_90D_AGO)

        r_fresh = ConfidenceEngine.initial_score("success", "state_manager_full")
        r_old = ConfidenceEngine.initial_score("success", "state_manager_full")

        rel_fresh = _compute_relevance(fresh, r_fresh, _NOW)
        rel_old = _compute_relevance(old, r_old, _NOW)
        assert rel_fresh > rel_old

    def test_failure_type_bonus(self):
        """Failure type has higher type bonus than episodic."""
        failure = _make_record("mem::f", memory_type="failure",
                                final_status="failed")
        episodic = _make_record("mem::e", memory_type="episodic")

        r = ConfidenceEngine.initial_score("success", "state_manager_full")
        rel_failure = _compute_relevance(failure, r, _NOW)
        rel_episodic = _compute_relevance(episodic, r, _NOW)
        assert rel_failure > rel_episodic

    def test_failed_plan_penalty_applied(self):
        """[C3] Success in failed plan gets relevance penalty."""
        standalone = _make_record("mem::s", executed_at=_1H_AGO)
        plan_s = _make_record(
            "mem::p", executed_at=_1H_AGO,
            plan_context=PlanContext(
                plan_request_id="req-p",
                total_steps=3,
                completed_steps=1,
                plan_status="failed",
            ),
        )

        r = ConfidenceEngine.initial_score("success", "state_manager_full")
        rel_standalone = _compute_relevance(standalone, r, _NOW)
        rel_plan = _compute_relevance(plan_s, r, _NOW)
        assert rel_standalone > rel_plan
        assert rel_standalone - rel_plan == pytest.approx(
            _FAILED_PLAN_PENALTY, abs=0.01,
        )
