"""
Ciel — Phase 3 Integration Tests

Full API-level tests verifying the Plan → Route → State → Execute pipeline.
Ensures backward compatibility with Phase 1/2 responses and validates
the Phase 3 execution system features.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


class TestPhase1Compatibility:
    """Single-step commands must produce identical Phase 1 responses."""

    async def test_single_step_success(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads"},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "success"
        assert d["data"]["files_moved"] > 0
        # No multi-step fields in single-step response
        assert "steps" not in d["data"]
        assert "execution_trace" not in d["data"]

    async def test_single_step_idempotency(self, client: AsyncClient):
        body = {"command": "clean downloads", "request_id": "p3-idem-001"}
        r1 = await client.post("/api/v1/execute", json=body)
        r2 = await client.post("/api/v1/execute", json=body)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()["data"]["files_moved"] == r2.json()["data"]["files_moved"]

    async def test_health_check(self, client: AsyncClient):
        r = await client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


class TestMultiStepWithStateTracking:
    """Multi-step commands use the Phase 3 execution system."""

    async def test_multi_step_includes_execution_trace(
        self, client: AsyncClient
    ):
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "p3-multi-001",
            },
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["is_multi_step"] is True
        assert d["data"]["total_steps"] == 2
        # Phase 3: execution_trace is present
        assert "execution_trace" in d["data"]
        assert len(d["data"]["execution_trace"]) > 0

    async def test_multi_step_trace_shows_transitions(
        self, client: AsyncClient
    ):
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and sort files",
                "request_id": "p3-multi-002",
            },
        )
        d = r.json()
        trace = d["data"]["execution_trace"]
        # Should contain running and success transitions for each step
        to_statuses = [t["to"] for t in trace]
        assert "running" in to_statuses
        assert "success" in to_statuses

    async def test_multi_step_steps_have_retry_count(
        self, client: AsyncClient
    ):
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "p3-multi-003",
            },
        )
        d = r.json()
        for step in d["data"]["steps"]:
            assert "retries" in step
            assert step["retries"] >= 0


class TestPlanningRejection:
    """Planning strict mode still works with Phase 3."""

    async def test_partial_invalid_rejected(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads and hack mainframe"},
        )
        assert r.status_code == 400
        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"

    async def test_fully_unknown_rejected(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "destroy everything"},
        )
        assert r.status_code == 400
