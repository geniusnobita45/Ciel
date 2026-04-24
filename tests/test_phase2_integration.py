"""
Ciel — Phase 2 Integration Tests

Full API-level tests verifying the Plan → Route → Execute pipeline.
Ensures backward compatibility with Phase 1 single-step responses.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


class TestSingleStepBackwardCompatibility:
    """
    Phase 1 single-step commands MUST produce identical API responses
    after Phase 2 integration.
    """

    async def test_clean_downloads_success(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads"},
        )
        assert r.status_code == 200

        d = r.json()
        assert d["status"] == "success"
        assert d["request_id"]
        assert d["message"]
        assert d["data"]["files_moved"] > 0
        assert "timestamp" in d

    async def test_idempotent_duplicate_request(self, client: AsyncClient):
        body = {"command": "clean downloads", "request_id": "idem-p2-001"}
        r1 = await client.post("/api/v1/execute", json=body)
        r2 = await client.post("/api/v1/execute", json=body)

        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()["data"]["files_moved"] == r2.json()["data"]["files_moved"]

    async def test_unknown_command_returns_400(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "hack the mainframe"},
        )
        assert r.status_code == 400
        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"
        assert detail["error"]["layer"] == "planner"

    async def test_health_check(self, client: AsyncClient):
        r = await client.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


class TestMultiStepExecution:
    """Tests for multi-step command planning and execution."""

    async def test_multi_step_all_valid(self, client: AsyncClient):
        """Two valid sub-commands both execute successfully."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "multi-001",
            },
        )
        assert r.status_code == 200

        d = r.json()
        assert d["data"]["is_multi_step"] is True
        assert d["data"]["total_steps"] == 2
        assert d["data"]["completed_steps"] == 2
        assert len(d["data"]["steps"]) == 2
        assert d["data"]["steps"][0]["status"] == "success"
        assert d["data"]["steps"][1]["status"] == "success"

    async def test_multi_step_partial_invalid_rejected(
        self, client: AsyncClient
    ):
        """One valid + one invalid sub-command → entire plan rejected."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and hack mainframe",
                "request_id": "multi-reject-001",
            },
        )
        assert r.status_code == 400

        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"
        assert "planning_details" in detail
        assert len(detail["planning_details"]["valid_tasks"]) == 1
        assert len(detail["planning_details"]["rejected_tasks"]) == 1

    async def test_multi_step_all_invalid_rejected(
        self, client: AsyncClient
    ):
        """All sub-commands invalid → plan rejected with full details."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "hack mainframe and nuke servers",
                "request_id": "multi-reject-002",
            },
        )
        assert r.status_code == 400

        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"
        assert len(detail["planning_details"]["rejected_tasks"]) == 2
        assert len(detail["planning_details"]["valid_tasks"]) == 0


class TestPlanningDetails:
    """Tests for planning rejection detail response quality."""

    async def test_rejection_includes_reason(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "destroy everything"},
        )
        assert r.status_code == 400

        detail = r.json()["detail"]
        rejected = detail["planning_details"]["rejected_tasks"]
        assert len(rejected) == 1
        assert rejected[0]["reason"]
        assert rejected[0]["command"]

    async def test_rejection_includes_valid_tasks_found(
        self, client: AsyncClient
    ):
        """Even in rejection, valid tasks are reported for observability."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "organize downloads and delete system32"},
        )
        assert r.status_code == 400

        detail = r.json()["detail"]
        valid = detail["planning_details"]["valid_tasks"]
        rejected = detail["planning_details"]["rejected_tasks"]
        # One valid task was found but not executed
        assert len(valid) == 1
        assert valid[0]["skill"] == "file_organizer"
        # One rejected
        assert len(rejected) == 1


class TestResponseContractFreeze:
    """Verify Phase 1 API contract is preserved."""

    async def test_success_response_shape(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads", "request_id": "shape-001"},
        )
        d = r.json()
        required = {"request_id", "status", "message", "data", "timestamp"}
        assert required.issubset(set(d.keys()))
        assert d["request_id"] == "shape-001"
        assert isinstance(d["status"], str)
        assert isinstance(d["data"], dict)

    async def test_error_response_shape(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/execute",
            json={"command": "unknown xyz"},
        )
        detail = r.json()["detail"]
        err = detail["error"]
        assert "code" in err
        assert "layer" in err
        assert "detail" in err
        assert "recoverable" in err
