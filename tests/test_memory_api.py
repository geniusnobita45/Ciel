"""
Ciel — Phase 4.5 Tests: Memory API Endpoints

Tests all 6 memory endpoints:
1. GET /memory/query
2. GET /memory/{memory_id}
3. GET /memory/failures/{intent}
4. GET /memory/pattern/{intent}
5. GET /memory/contradictions/{memory_id}
6. GET /memory/request/{request_id}

Also tests golden contracts:
- Response schema compliance
- 404 on missing records
- H2: retrieval never modifies store
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from memory.retrieval import RetrievalEngine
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
    executed_at: datetime | None = None,
    failure_reason: str | None = None,
    contradiction_markers: list[str] | None = None,
    plan_context: PlanContext | None = None,
    confidence: float = 0.9,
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
        plan_context=plan_context,
    )


@pytest.fixture
async def store(tmp_path):
    db_path = tmp_path / "test_api_memory.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
async def client(store, tmp_path):
    """Create a test client with memory components wired in."""
    from fastapi import FastAPI
    from api.memory_router import memory_router

    app = FastAPI()
    app.state.memory_store = store
    app.state.retrieval_engine = RetrievalEngine(store)
    app.include_router(memory_router, prefix="/api/v1")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


# ═════════════════════════════════════════════════════════════
# ENDPOINT 1: GET /memory/query
# ═════════════════════════════════════════════════════════════


class TestQueryEndpoint:

    async def test_query_empty(self, client):
        resp = await client.get("/api/v1/memory/query")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_found"] == 0
        assert data["results"] == []

    async def test_query_by_intent(self, client, store):
        await store.insert(_make_record("mem::1", intent="organize_files"))
        await store.insert(_make_record(
            "mem::2", request_id="req-2", intent="clean_temp",
        ))

        resp = await client.get(
            "/api/v1/memory/query",
            params={"intent": "organize_files"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_found"] == 1
        assert data["results"][0]["record"]["intent"] == "organize_files"

    async def test_query_response_schema(self, client, store):
        await store.insert(_make_record("mem::1"))

        resp = await client.get("/api/v1/memory/query")
        data = resp.json()

        # Top-level keys
        assert "results" in data
        assert "total_found" in data
        assert "has_contradictions" in data
        assert "has_failures" in data

        # Result keys
        result = data["results"][0]
        assert "record" in result
        assert "relevance_score" in result
        assert "confidence_recomputed" in result
        assert "is_contradicted" in result

        # Record keys
        record = result["record"]
        assert "memory_id" in record
        assert "confidence" in record
        assert "final_status" in record


# ═════════════════════════════════════════════════════════════
# ENDPOINT 2: GET /memory/{memory_id}
# ═════════════════════════════════════════════════════════════


class TestGetByIdEndpoint:

    async def test_get_existing(self, client, store):
        await store.insert(_make_record("mem::exists"))

        resp = await client.get("/api/v1/memory/record/mem::exists")
        assert resp.status_code == 200
        data = resp.json()
        assert data["memory_id"] == "mem::exists"

    async def test_get_missing_returns_404(self, client):
        resp = await client.get("/api/v1/memory/record/mem::nonexistent")
        assert resp.status_code == 404


# ═════════════════════════════════════════════════════════════
# ENDPOINT 3: GET /memory/failures/{intent}
# ═════════════════════════════════════════════════════════════


class TestFailuresEndpoint:

    async def test_get_failures(self, client, store):
        await store.insert(_make_record(
            "mem::f", request_id="req-f",
            final_status="failed", memory_type="failure",
            failure_reason="FileNotFoundError",
        ))

        resp = await client.get("/api/v1/memory/failures/organize_files")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["record"]["final_status"] == "failed"

    async def test_no_failures_empty(self, client, store):
        await store.insert(_make_record("mem::s"))

        resp = await client.get("/api/v1/memory/failures/organize_files")
        assert resp.status_code == 200
        assert resp.json() == []


# ═════════════════════════════════════════════════════════════
# ENDPOINT 4: GET /memory/pattern/{intent}
# ═════════════════════════════════════════════════════════════


class TestPatternEndpoint:

    async def test_no_pattern(self, client, store):
        await store.insert(_make_record("mem::s"))

        resp = await client.get("/api/v1/memory/pattern/organize_files")
        assert resp.status_code == 200
        data = resp.json()
        assert "detail" in data  # "No failures detected"

    async def test_pattern_detected(self, client, store):
        from datetime import datetime, timezone
        now_real = datetime.now(timezone.utc)
        for i in range(3):
            await store.insert(_make_record(
                f"mem::f{i}", request_id=f"req-f{i}",
                final_status="failed", memory_type="failure",
                failure_reason=f"Error_{i}",
                executed_at=now_real - timedelta(hours=i),
            ))

        resp = await client.get("/api/v1/memory/pattern/organize_files")
        assert resp.status_code == 200
        data = resp.json()
        assert data["failure_count"] == 3
        assert "CAUTION" in data["recommendation"]


# ═════════════════════════════════════════════════════════════
# ENDPOINT 5: GET /memory/contradictions/{memory_id}
# ═════════════════════════════════════════════════════════════


class TestContradictionsEndpoint:

    async def test_get_contradictions(self, client, store):
        await store.insert(_make_record(
            "mem::a", contradiction_markers=["mem::b"],
        ))
        await store.insert(_make_record(
            "mem::b", request_id="req-b",
            final_status="failed", memory_type="failure",
            contradiction_markers=["mem::a"],
        ))

        resp = await client.get("/api/v1/memory/contradictions/mem::a")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["memory_id"] == "mem::b"

    async def test_no_contradictions(self, client, store):
        await store.insert(_make_record("mem::clean"))

        resp = await client.get("/api/v1/memory/contradictions/mem::clean")
        assert resp.status_code == 200
        assert resp.json() == []


# ═════════════════════════════════════════════════════════════
# ENDPOINT 6: GET /memory/request/{request_id}
# ═════════════════════════════════════════════════════════════


class TestRequestEndpoint:

    async def test_get_by_request(self, client, store):
        await store.insert(_make_record("mem::1", request_id="req-x"))
        await store.insert(_make_record(
            "mem::2", request_id="req-x", intent="other_task",
        ))

        resp = await client.get("/api/v1/memory/request/req-x")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2

    async def test_empty_request(self, client):
        resp = await client.get("/api/v1/memory/request/nonexistent")
        assert resp.status_code == 200
        assert resp.json() == []


# ═════════════════════════════════════════════════════════════
# GOLDEN CONTRACTS
# ═════════════════════════════════════════════════════════════


class TestGoldenContracts:
    """H2: Retrieval never modifies store."""

    async def test_query_does_not_modify_store(self, client, store):
        """Multiple queries don't change stored confidence."""
        await store.insert(_make_record("mem::stable"))

        for _ in range(5):
            await client.get("/api/v1/memory/query")

        record = await store.get("mem::stable")
        assert record.confidence == 0.9

    async def test_get_does_not_modify_store(self, client, store):
        """Multiple gets don't change stored confidence."""
        await store.insert(_make_record("mem::stable"))

        for _ in range(5):
            await client.get("/api/v1/memory/record/mem::stable")

        record = await store.get("mem::stable")
        assert record.confidence == 0.9

