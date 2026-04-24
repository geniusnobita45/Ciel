"""
Tests — OS Agent

Tests for the OS agent wrapper.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agents.os_agent.agent import OSAgent
from api.schemas.task import TaskPayload
from config.constants import TaskStatus
from skills.registry import SkillRegistry


class TestOSAgent:
    """Tests for the OS agent."""

    async def test_handles_file_organizer_task(
        self, skill_registry: SkillRegistry, tmp_downloads: Path
    ):
        """OS agent correctly delegates to file_organizer skill."""
        agent = OSAgent(skill_registry)
        task = TaskPayload(
            request_id="agent-test-001",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        result = await agent.handle(task)

        assert result.agent == "os"
        assert result.skill == "file_organizer"
        assert result.status == TaskStatus.SUCCESS
        assert result.data["files_moved"] == 9
        assert "Organized" in result.message

    async def test_rejects_unsupported_skill(
        self, skill_registry: SkillRegistry
    ):
        """OS agent should reject skills it doesn't support."""
        agent = OSAgent(skill_registry)
        task = TaskPayload(
            request_id="agent-test-002",
            raw_command="do something",
            intent="unknown",
            agent="os",
            skill="nonexistent_skill",
            params={},
        )

        result = await agent.handle(task)

        assert result.status == TaskStatus.ERROR
        assert "does not support" in result.error
