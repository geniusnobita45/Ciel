"""
Ciel — Test Fixtures

Shared fixtures for all test modules.
Uses app.state injection — mirrors production wiring exactly.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from agents.base_agent import BaseAgent
from agents.os_agent.agent import OSAgent
from agents.registry import AgentRegistry
from api.schemas.task import SkillResult
from config.constants import TaskStatus
from config.settings import get_settings
from core.classifier.command_classifier import CommandClassifier
from core.planner.planner import Planner
from core.planner.task_decomposer import TaskDecomposer
from core.router.agent_router import AgentRouter
from execution.executor import Executor
from execution.tool_runner import ToolRunner
from main import create_app
from safety.permission_manager import PermissionManager
from skills.base_skill import BaseSkill
from skills.os.file_organizer import FileOrganizerSkill
from skills.registry import SkillRegistry
from utils.logger import setup_logging


@pytest.fixture
def tmp_downloads(tmp_path: Path) -> Path:
    """
    Create a temporary 'downloads' directory populated with sample files.
    Returns the path to the directory.
    """
    files = {
        "photo.jpg": b"fake image data",
        "report.pdf": b"fake pdf data",
        "video.mp4": b"fake video data",
        "song.mp3": b"fake audio data",
        "archive.zip": b"fake zip data",
        "script.py": b"print('hello')",
        "installer.exe": b"fake exe data",
        "readme.txt": b"readme content",
        "mystery.xyz": b"unknown type",
    }

    downloads = tmp_path / "downloads"
    downloads.mkdir()

    for name, content in files.items():
        (downloads / name).write_bytes(content)

    return downloads


@pytest.fixture
def empty_downloads(tmp_path: Path) -> Path:
    """Create an empty temporary directory."""
    downloads = tmp_path / "empty_downloads"
    downloads.mkdir()
    return downloads


@pytest.fixture
def skill_registry() -> SkillRegistry:
    """Pre-configured skill registry with FileOrganizerSkill."""
    registry = SkillRegistry()
    registry.register(FileOrganizerSkill())
    return registry


@pytest.fixture
def agent_registry(skill_registry: SkillRegistry) -> AgentRegistry:
    """Pre-configured agent registry with OSAgent."""
    registry = AgentRegistry()
    registry.register(OSAgent(skill_registry))
    return registry


@pytest.fixture
def permission_manager() -> PermissionManager:
    """Default permission manager."""
    return PermissionManager()


@pytest.fixture
def executor(
    agent_registry: AgentRegistry,
    permission_manager: PermissionManager,
) -> Executor:
    """Pre-configured executor."""
    return Executor(
        agent_registry=agent_registry,
        permission_manager=permission_manager,
    )


@pytest.fixture
def tool_runner(executor: Executor) -> ToolRunner:
    """Pre-configured tool runner wrapping the executor."""
    return ToolRunner(executor=executor)


@pytest.fixture
def classifier(tmp_downloads: Path, monkeypatch) -> CommandClassifier:
    """
    Classifier with default_downloads_path overridden to tmp_downloads.
    """
    monkeypatch.setenv("CIEL_DEFAULT_DOWNLOADS_PATH", str(tmp_downloads))
    # Clear the settings cache so it picks up the new env var
    get_settings.cache_clear()
    cls = CommandClassifier()
    yield cls
    # Restore
    get_settings.cache_clear()


@pytest.fixture
def decomposer() -> TaskDecomposer:
    """Task decomposer instance."""
    return TaskDecomposer()


@pytest.fixture
def planner(
    classifier: CommandClassifier,
    decomposer: TaskDecomposer,
    skill_registry: SkillRegistry,
    agent_registry: AgentRegistry,
) -> Planner:
    """Pre-configured planner with real classifier and registries."""
    return Planner(
        classifier=classifier,
        decomposer=decomposer,
        skill_registry=skill_registry,
        agent_registry=agent_registry,
    )


@pytest.fixture
def agent_router(agent_registry: AgentRegistry) -> AgentRouter:
    """Pre-configured agent router."""
    return AgentRouter(agent_registry=agent_registry)


@pytest.fixture
async def client(tmp_downloads: Path, monkeypatch) -> AsyncClient:
    """
    Async HTTP client wired to the full FastAPI app.
    Uses app.state injection — same pattern as production.
    """
    monkeypatch.setenv("CIEL_DEFAULT_DOWNLOADS_PATH", str(tmp_downloads))
    get_settings.cache_clear()

    setup_logging()

    app = create_app()

    # Wire services directly onto app.state (same as lifespan does)
    s_registry = SkillRegistry()
    s_registry.register(FileOrganizerSkill())

    a_registry = AgentRegistry()
    a_registry.register(OSAgent(s_registry))

    pm = PermissionManager()
    exe = Executor(agent_registry=a_registry, permission_manager=pm)
    cls = CommandClassifier()

    decomp = TaskDecomposer()
    pln = Planner(
        classifier=cls,
        decomposer=decomp,
        skill_registry=s_registry,
        agent_registry=a_registry,
    )
    a_router = AgentRouter(agent_registry=a_registry)
    t_runner = ToolRunner(executor=exe)

    app.state.classifier = cls
    app.state.executor = exe
    app.state.skill_registry = s_registry
    app.state.agent_registry = a_registry
    app.state.planner = pln
    app.state.agent_router = a_router
    app.state.tool_runner = t_runner

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as ac:
        yield ac

    get_settings.cache_clear()


# ── Test-Only Skill and Agent for Timeout Testing ────────────


class SlowSkill(BaseSkill):
    """A skill that sleeps for a configurable duration. For testing timeouts."""

    def __init__(self, delay_seconds: float = 60.0) -> None:
        self._delay_seconds = delay_seconds
        super().__init__()

    @property
    def name(self) -> str:
        return "slow_skill"

    def validate_params(self, params: dict[str, Any]) -> None:
        pass  # No params required

    async def _execute(self, params: dict[str, Any]) -> dict[str, Any]:
        await asyncio.sleep(self._delay_seconds)
        return {"message": "Slow skill completed."}


class TestAgent(BaseAgent):
    """
    Test-only agent that supports both file_organizer and slow_skill.
    Used for timeout and error propagation testing.
    """

    @property
    def name(self) -> str:
        return "os"

    @property
    def supported_skills(self) -> list[str]:
        return ["file_organizer", "slow_skill"]


@pytest.fixture
def slow_skill() -> SlowSkill:
    """A skill that sleeps for 60s — will trigger timeout."""
    return SlowSkill(delay_seconds=60.0)


@pytest.fixture
def slow_executor(slow_skill: SlowSkill, monkeypatch) -> Executor:
    """
    Executor wired with a SlowSkill-capable agent for timeout testing.
    Uses a 1-second timeout to keep tests fast.
    """
    monkeypatch.setenv("CIEL_EXECUTION_TIMEOUT_SECONDS", "1")
    get_settings.cache_clear()

    s_registry = SkillRegistry()
    s_registry.register(slow_skill)
    s_registry.register(FileOrganizerSkill())

    agent = TestAgent(s_registry)

    a_registry = AgentRegistry()
    a_registry.register(agent)

    pm = PermissionManager()
    exe = Executor(agent_registry=a_registry, permission_manager=pm)

    yield exe

    get_settings.cache_clear()
