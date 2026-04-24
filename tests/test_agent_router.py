"""
Ciel — Agent Router Tests

Verifies deterministic task-to-agent routing and validation.
"""

from __future__ import annotations

import pytest

from agents.os_agent.agent import OSAgent
from agents.registry import AgentRegistry
from api.schemas.task import TaskPayload
from core.planner.schemas import PlannedTask
from core.router.agent_router import AgentRouter, RoutingError
from skills.os.file_organizer import FileOrganizerSkill
from skills.registry import SkillRegistry


class TestAgentRouter:
    """Tests for the agent router."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.skill_registry = SkillRegistry()
        self.skill_registry.register(FileOrganizerSkill())

        self.agent_registry = AgentRegistry()
        self.agent_registry.register(OSAgent(self.skill_registry))

        self.router = AgentRouter(agent_registry=self.agent_registry)

    # ── Successful routing ───────────────────────────────────

    def test_valid_task_produces_task_payload(self):
        planned = PlannedTask(
            task="organize_files",
            agent="os",
            skill="file_organizer",
            confidence=1.0,
            priority=1,
            params={"target_directory": "/tmp/test", "strategy": "by_type"},
            raw_command="clean downloads",
        )
        result = self.router.resolve(planned, request_id="req-001")

        assert isinstance(result, TaskPayload)
        assert result.request_id == "req-001"
        assert result.intent == "organize_files"
        assert result.agent == "os"
        assert result.skill == "file_organizer"
        assert result.confidence == 1.0
        assert result.params["target_directory"] == "/tmp/test"

    def test_task_payload_has_unique_task_id(self):
        planned = PlannedTask(
            task="organize_files",
            agent="os",
            skill="file_organizer",
            confidence=1.0,
            priority=1,
            raw_command="clean downloads",
        )
        r1 = self.router.resolve(planned, request_id="req-001")
        r2 = self.router.resolve(planned, request_id="req-002")
        assert r1.task_id != r2.task_id

    # ── Agent not found ──────────────────────────────────────

    def test_unknown_agent_raises_routing_error(self):
        planned = PlannedTask(
            task="organize_files",
            agent="nonexistent",
            skill="file_organizer",
            confidence=1.0,
            priority=1,
            raw_command="clean downloads",
        )
        with pytest.raises(RoutingError) as exc:
            self.router.resolve(planned, request_id="req-001")
        assert "nonexistent" in str(exc.value)

    # ── Skill not supported by agent ─────────────────────────

    def test_unsupported_skill_raises_routing_error(self):
        planned = PlannedTask(
            task="summarize_results",
            agent="os",
            skill="summarizer",
            confidence=1.0,
            priority=1,
            raw_command="summarize results",
        )
        with pytest.raises(RoutingError) as exc:
            self.router.resolve(planned, request_id="req-001")
        assert "summarizer" in str(exc.value)
        assert "does not support" in str(exc.value)

    # ── Multiple tasks route correctly ───────────────────────

    def test_multiple_tasks_route_independently(self):
        planned1 = PlannedTask(
            task="organize_files",
            agent="os",
            skill="file_organizer",
            confidence=1.0,
            priority=1,
            params={"target_directory": "/a"},
            raw_command="clean downloads",
        )
        planned2 = PlannedTask(
            task="organize_files",
            agent="os",
            skill="file_organizer",
            confidence=1.0,
            priority=2,
            params={"target_directory": "/b"},
            raw_command="sort files",
        )
        r1 = self.router.resolve(planned1, request_id="req-001")
        r2 = self.router.resolve(planned2, request_id="req-001")

        assert r1.params["target_directory"] == "/a"
        assert r2.params["target_directory"] == "/b"
        assert r1.task_id != r2.task_id
