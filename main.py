"""
Ciel — Application Entry Point

Assembles all components and starts the FastAPI server.
This is the ONLY place where dependency wiring happens.

All services are stored on app.state and injected via
FastAPI's Depends() mechanism (see api/dependencies.py).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agents.os_agent.agent import OSAgent
from agents.registry import AgentRegistry
from api.middleware.error_handler import GlobalErrorHandlerMiddleware
from api.memory_router import memory_router
from api.router import router
from config.settings import get_settings
from core.classifier.command_classifier import CommandClassifier
from core.planner.planner import Planner
from core.planner.task_decomposer import TaskDecomposer
from core.router.agent_router import AgentRouter
from execution.executor import Executor
from execution.tool_runner import ToolRunner
from safety.permission_manager import PermissionManager
from skills.os.file_organizer import FileOrganizerSkill
from skills.registry import SkillRegistry
from memory.retrieval import RetrievalEngine
from memory.store import MemoryStore
from utils.logger import get_logger, setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown lifecycle."""
    # ── Startup ──────────────────────────────────────────────
    setup_logging()
    logger = get_logger("main")
    settings = get_settings()

    logger.info(
        "ciel_starting",
        name=settings.app_name,
        version=settings.app_version,
    )

    # 1. Build Skill Registry
    skill_registry = SkillRegistry()
    skill_registry.register(FileOrganizerSkill())

    # 2. Build Agent Registry
    agent_registry = AgentRegistry()
    agent_registry.register(OSAgent(skill_registry))

    # 3. Build Safety Layer
    permission_manager = PermissionManager()

    # 4. Build Executor
    executor = Executor(
        agent_registry=agent_registry,
        permission_manager=permission_manager,
    )

    # 5. Build Classifier
    classifier = CommandClassifier()

    # 6. Build Planning Layer (Phase 2)
    decomposer = TaskDecomposer()
    planner = Planner(
        classifier=classifier,
        decomposer=decomposer,
        skill_registry=skill_registry,
        agent_registry=agent_registry,
    )

    # 7. Build Router (Phase 2)
    agent_router = AgentRouter(agent_registry=agent_registry)

    # 8. Build Execution System (Phase 3)
    tool_runner = ToolRunner(executor=executor)

    # 9. Build Memory Layer (Phase 4)
    memory_store = MemoryStore(settings.memory_db_path)
    await memory_store.initialize()
    retrieval_engine = RetrievalEngine(memory_store)

    # 10. Store on app.state for dependency injection
    app.state.classifier = classifier
    app.state.executor = executor
    app.state.skill_registry = skill_registry
    app.state.agent_registry = agent_registry
    app.state.planner = planner
    app.state.agent_router = agent_router
    app.state.tool_runner = tool_runner
    app.state.memory_store = memory_store
    app.state.retrieval_engine = retrieval_engine

    logger.info(
        "ciel_ready",
        skills=skill_registry.list_skills(),
        agents=agent_registry.list_agents(),
    )

    yield

    # ── Shutdown ─────────────────────────────────────────────
    logger.info("ciel_shutting_down")
    await memory_store.close()


def create_app() -> FastAPI:
    """Factory function for the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Ciel — The Manas-class AI Assistant System. "
            "Phase 3: Reliable multi-step execution engine."
        ),
        lifespan=lifespan,
    )

    # Middleware
    app.add_middleware(GlobalErrorHandlerMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    app.include_router(router, prefix="/api/v1", tags=["Commands"])
    app.include_router(memory_router, prefix="/api/v1", tags=["Memory"])

    return app


# ── Application instance ────────────────────────────────────
app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
