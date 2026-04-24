"""
Ciel — Phase 4.7 Tests: Reflection Layer

Test groups:
A. Report generation — basic, filtered, empty
B. Intent insights — success rates, failure reasons
C. Temporal trends — windowed analysis
D. Safety — no mutation, no confidence change [R4/H2]
E. Confidence distribution
F. Contradiction detection
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from memory.reflection import (
    ReflectionEngine,
    ReflectionReport,
    IntentInsight,
    TemporalTrend,
)
from memory.schemas import MemoryRecord, MemoryType
from memory.store import MemoryStore


# ── Fixed Timestamps ─────────────────────────────────────────

_NOW = datetime(2026, 4, 20, 12, 0, 0, tzinfo=timezone.utc)
_1H_AGO = _NOW - timedelta(hours=1)
_12H_AGO = _NOW - timedelta(hours=12)
_3D_AGO = _NOW - timedelta(days=3)
_10D_AGO = _NOW - timedelta(days=10)
_45D_AGO = _NOW - timedelta(days=45)


# ── Helpers ──────────────────────────────────────────────────

def _make_record(
    memory_id: str,
    request_id: str = "req-001",
    intent: str = "organize_files",
    final_status: str = "success",
    memory_type: str = "episodic",
    confidence: float = 0.9,
    executed_at: datetime | None = None,
    failure_reason: str | None = None,
    contradiction_markers: list[str] | None = None,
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
        structured_outcome={"files": 42},
        confidence=confidence,
        confidence_basis="full_trace_verified",
        memory_type=memory_type,
        trace_source="state_manager_full",
        executed_at=executed_at or _NOW,
        failure_reason=failure_reason,
        contradiction_markers=contradiction_markers or [],
    )


@pytest.fixture
async def store(tmp_path):
    db_path = tmp_path / "test_reflection.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
async def engine(store):
    return ReflectionEngine(store)


# ═════════════════════════════════════════════════════════════
# SECTION A — REPORT GENERATION
# ═════════════════════════════════════════════════════════════


class TestReportGeneration:

    async def test_empty_store_report(self, engine):
        report = await engine.generate_report()
        assert report.total_records_analyzed == 0
        assert report.intent_insights == []
        assert report.temporal_trends == []

    async def test_basic_report(self, engine, store):
        await store.insert(_make_record("mem::1"))
        await store.insert(_make_record("mem::2", request_id="req-2"))

        report = await engine.generate_report()
        assert report.total_records_analyzed == 2
        assert len(report.intent_insights) == 1
        assert report.intent_insights[0].intent == "organize_files"

    async def test_filtered_by_intent(self, engine, store):
        await store.insert(_make_record("mem::1", intent="organize_files"))
        await store.insert(_make_record(
            "mem::2", request_id="req-2", intent="clean_temp",
        ))

        report = await engine.generate_report(intent="organize_files")
        assert report.total_records_analyzed == 1
        assert report.intent_insights[0].intent == "organize_files"

    async def test_report_bounded(self, engine, store):
        for i in range(20):
            await store.insert(_make_record(
                f"mem::{i}", request_id=f"req-{i}",
            ))

        report = await engine.generate_report(limit=5)
        assert report.total_records_analyzed == 5


# ═════════════════════════════════════════════════════════════
# SECTION B — INTENT INSIGHTS
# ═════════════════════════════════════════════════════════════


class TestIntentInsights:

    async def test_success_rate(self, engine, store):
        await store.insert(_make_record("mem::s1", request_id="req-s1"))
        await store.insert(_make_record("mem::s2", request_id="req-s2"))
        await store.insert(_make_record(
            "mem::f1", request_id="req-f1",
            final_status="failed", memory_type="failure",
        ))

        report = await engine.generate_report()
        insight = report.intent_insights[0]
        assert insight.success_count == 2
        assert insight.failure_count == 1
        assert insight.success_rate == pytest.approx(2 / 3, abs=0.01)

    async def test_failure_reasons_collected(self, engine, store):
        await store.insert(_make_record(
            "mem::f1", request_id="req-f1",
            final_status="failed", memory_type="failure",
            failure_reason="FileNotFoundError",
        ))
        await store.insert(_make_record(
            "mem::f2", request_id="req-f2",
            final_status="failed", memory_type="failure",
            failure_reason="PermissionDenied",
        ))

        report = await engine.generate_report()
        insight = report.intent_insights[0]
        assert "FileNotFoundError" in insight.common_failure_reasons
        assert "PermissionDenied" in insight.common_failure_reasons

    async def test_timeout_counted(self, engine, store):
        await store.insert(_make_record(
            "mem::t1", request_id="req-t1",
            final_status="timeout", memory_type="failure",
        ))

        report = await engine.generate_report()
        assert report.intent_insights[0].timeout_count == 1

    async def test_get_single_intent_insight(self, engine, store):
        await store.insert(_make_record("mem::1"))

        insight = await engine.get_intent_insight("organize_files")
        assert insight is not None
        assert insight.intent == "organize_files"

    async def test_missing_intent_returns_none(self, engine, store):
        insight = await engine.get_intent_insight("nonexistent")
        assert insight is None


# ═════════════════════════════════════════════════════════════
# SECTION C — TEMPORAL TRENDS
# ═════════════════════════════════════════════════════════════


class TestTemporalTrends:

    async def test_recent_records_in_24h(self, engine, store):
        from datetime import datetime, timezone
        recent = datetime.now(timezone.utc) - timedelta(hours=1)
        await store.insert(_make_record("mem::r", executed_at=recent))

        report = await engine.generate_report()
        trend_24h = next(
            t for t in report.temporal_trends
            if t.window_label == "last_24h"
        )
        assert trend_24h.execution_count == 1
        assert trend_24h.success_rate == 1.0

    async def test_old_records_not_in_24h(self, engine, store):
        await store.insert(_make_record("mem::old", executed_at=_3D_AGO))

        report = await engine.generate_report()
        trend_24h = next(
            t for t in report.temporal_trends
            if t.window_label == "last_24h"
        )
        assert trend_24h.execution_count == 0

    async def test_three_windows_generated(self, engine, store):
        await store.insert(_make_record("mem::1"))

        report = await engine.generate_report()
        labels = {t.window_label for t in report.temporal_trends}
        assert labels == {"last_24h", "last_7d", "last_30d"}


# ═════════════════════════════════════════════════════════════
# SECTION D — SAFETY (R4/H2)
# ═════════════════════════════════════════════════════════════


class TestReflectionSafety:
    """[R4/H2] Reflection never modifies store."""

    async def test_report_does_not_modify_store(self, engine, store):
        await store.insert(_make_record("mem::1", confidence=0.9))

        for _ in range(10):
            await engine.generate_report()

        record = await store.get("mem::1")
        assert record.confidence == 0.9

    async def test_insight_does_not_modify_store(self, engine, store):
        await store.insert(_make_record("mem::1", confidence=0.9))

        for _ in range(10):
            await engine.get_intent_insight("organize_files")

        record = await store.get("mem::1")
        assert record.confidence == 0.9

    async def test_no_write_methods_on_engine(self, engine):
        """ReflectionEngine has no write/update/insert methods."""
        forbidden = [
            "write", "insert", "update", "delete",
            "correct", "supersede", "modify",
        ]
        for method in forbidden:
            assert not hasattr(engine, method), (
                f"FORBIDDEN method '{method}' found on ReflectionEngine"
            )


# ═════════════════════════════════════════════════════════════
# SECTION E — CONFIDENCE DISTRIBUTION
# ═════════════════════════════════════════════════════════════


class TestConfidenceDistribution:

    async def test_all_high_confidence(self, engine, store):
        await store.insert(_make_record("mem::1", confidence=0.95))
        await store.insert(_make_record("mem::2", request_id="r2", confidence=0.85))

        report = await engine.generate_report()
        assert report.confidence_distribution["0.8-1.0"] == 2

    async def test_mixed_confidence(self, engine, store):
        await store.insert(_make_record("mem::h", confidence=0.9))
        await store.insert(_make_record("mem::l", request_id="r2", confidence=0.3))

        report = await engine.generate_report()
        assert report.confidence_distribution["0.8-1.0"] == 1
        assert report.confidence_distribution["0.2-0.4"] == 1


# ═════════════════════════════════════════════════════════════
# SECTION F — CONTRADICTION DETECTION
# ═════════════════════════════════════════════════════════════


class TestContradictionDetection:

    async def test_contradiction_counted(self, engine, store):
        await store.insert(_make_record(
            "mem::a", contradiction_markers=["mem::b"],
        ))
        await store.insert(_make_record("mem::b", request_id="r2"))

        report = await engine.generate_report()
        assert report.contradiction_count == 1

    async def test_intent_contradiction_flagged(self, engine, store):
        await store.insert(_make_record(
            "mem::a", contradiction_markers=["mem::b"],
        ))

        report = await engine.generate_report()
        assert report.intent_insights[0].has_contradictions is True

    async def test_no_contradictions(self, engine, store):
        await store.insert(_make_record("mem::clean"))

        report = await engine.generate_report()
        assert report.contradiction_count == 0
        assert report.intent_insights[0].has_contradictions is False
