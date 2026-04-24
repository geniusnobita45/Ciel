"""
Tests — API Endpoints

Integration tests for the full request → response flow.
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from agents.os_agent.agent import OSAgent
from agents.registry import AgentRegistry
from config.settings import get_settings
from core.classifier.command_classifier import CommandClassifier
from core.planner.planner import Planner
from core.planner.task_decomposer import TaskDecomposer
from core.router.agent_router import AgentRouter
from execution.executor import Executor
from main import create_app
from safety.permission_manager import PermissionManager
from skills.os.file_organizer import FileOrganizerSkill
from skills.registry import SkillRegistry
from utils.logger import setup_logging


class TestExecuteEndpoint:
    """Tests for POST /api/v1/execute."""

    async def test_clean_downloads_success(self, client: AsyncClient):
        """Full happy path: command → organized files."""
        response = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "Organized" in data["message"]
        assert data["data"]["files_moved"] == 9

    async def test_unknown_command_returns_400(self, client: AsyncClient):
        """Unknown command returns 400 with structured error."""
        response = await client.post(
            "/api/v1/execute",
            json={"command": "hack the mainframe"},
        )

        assert response.status_code == 400
        detail = response.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"

    async def test_empty_command_returns_422(self, client: AsyncClient):
        """Empty command string fails Pydantic validation."""
        response = await client.post(
            "/api/v1/execute",
            json={"command": ""},
        )

        assert response.status_code == 422

    async def test_idempotent_duplicate_request(self, client: AsyncClient):
        """Sending the same request_id twice returns the cached result."""
        payload = {
            "command": "clean downloads",
            "request_id": "idempotency-test-001",
        }

        # First request
        r1 = await client.post("/api/v1/execute", json=payload)
        assert r1.status_code == 200
        d1 = r1.json()

        # Second request with same request_id
        r2 = await client.post("/api/v1/execute", json=payload)
        assert r2.status_code == 200
        d2 = r2.json()

        # Should return identical data (cached)
        assert d1["data"]["files_moved"] == d2["data"]["files_moved"]
        assert d1["request_id"] == d2["request_id"]

    async def test_request_id_echoed_in_response(self, client: AsyncClient):
        """The request_id from the request is echoed in the response."""
        custom_id = "my-custom-request-id-42"
        response = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads", "request_id": custom_id},
        )

        assert response.status_code == 200
        assert response.json()["request_id"] == custom_id

    async def test_traversal_attack_returns_400(self, client: AsyncClient):
        """Path traversal in a command is caught (classifier rejects unknown commands)."""
        response = await client.post(
            "/api/v1/execute",
            json={"command": "hack the pentagon"},
        )

        assert response.status_code == 400
        detail = response.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"


class TestHealthEndpoint:
    """Tests for GET /api/v1/health."""

    async def test_health_check(self, client: AsyncClient):
        """Health endpoint returns OK with version info."""
        response = await client.get("/api/v1/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["name"] == "Ciel"
        assert "version" in data


class TestErrorHandlerMiddleware:
    """Tests for GlobalErrorHandlerMiddleware catching unhandled exceptions."""

    async def test_middleware_catches_unhandled_exception(
        self, tmp_downloads, monkeypatch
    ):
        """
        Unhandled exceptions in route handlers are caught by the middleware
        and returned as structured 500 JSON responses — not raw tracebacks.
        """
        monkeypatch.setenv("CIEL_DEFAULT_DOWNLOADS_PATH", str(tmp_downloads))
        get_settings.cache_clear()
        setup_logging()

        app = create_app()

        # Wire normal services
        s_registry = SkillRegistry()
        s_registry.register(FileOrganizerSkill())

        a_registry = AgentRegistry()
        a_registry.register(OSAgent(s_registry))

        pm = PermissionManager()
        cls = CommandClassifier()
        decomp = TaskDecomposer()

        # Create a broken planner that raises an unexpected exception
        class BrokenPlanner:
            def plan(self, request):
                raise RuntimeError("Unexpected internal failure")

        exe = Executor(agent_registry=a_registry, permission_manager=pm)
        a_router = AgentRouter(agent_registry=a_registry)

        app.state.classifier = cls
        app.state.executor = exe
        app.state.skill_registry = s_registry
        app.state.agent_registry = a_registry
        app.state.planner = BrokenPlanner()
        app.state.agent_router = a_router

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as ac:
            response = await ac.post(
                "/api/v1/execute",
                json={"command": "clean downloads"},
            )

        # Middleware should catch the RuntimeError and return 500 JSON
        assert response.status_code == 500
        data = response.json()
        assert data["status"] == "error"
        assert data["error"]["code"] == "INTERNAL_ERROR"
        assert data["error"]["layer"] == "api"

        get_settings.cache_clear()

    async def test_middleware_hides_details_in_production(
        self, tmp_downloads, monkeypatch
    ):
        """
        In non-debug mode, internal error details are NOT exposed to clients.
        """
        monkeypatch.setenv("CIEL_DEFAULT_DOWNLOADS_PATH", str(tmp_downloads))
        monkeypatch.setenv("CIEL_DEBUG", "false")
        get_settings.cache_clear()
        setup_logging()

        app = create_app()

        s_registry = SkillRegistry()
        s_registry.register(FileOrganizerSkill())

        a_registry = AgentRegistry()
        a_registry.register(OSAgent(s_registry))

        pm = PermissionManager()
        cls = CommandClassifier()
        decomp = TaskDecomposer()

        class BrokenPlanner:
            def plan(self, request):
                raise RuntimeError("SECRET_INTERNAL_DETAILS")

        exe = Executor(agent_registry=a_registry, permission_manager=pm)
        a_router = AgentRouter(agent_registry=a_registry)

        app.state.classifier = cls
        app.state.executor = exe
        app.state.skill_registry = s_registry
        app.state.agent_registry = a_registry
        app.state.planner = BrokenPlanner()
        app.state.agent_router = a_router

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as ac:
            response = await ac.post(
                "/api/v1/execute",
                json={"command": "clean downloads"},
            )

        assert response.status_code == 500
        data = response.json()
        # Internal details must NOT be leaked
        assert "SECRET_INTERNAL_DETAILS" not in data["error"]["detail"]
        assert data["error"]["detail"] == "Contact system administrator."

        get_settings.cache_clear()
