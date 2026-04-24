"""
Ciel — API Dependencies

FastAPI dependency injection functions.
Reads services from app.state (wired in lifespan).
"""

from __future__ import annotations

from fastapi import Request

from core.classifier.command_classifier import CommandClassifier
from core.planner.planner import Planner
from core.router.agent_router import AgentRouter
from execution.executor import Executor
from execution.tool_runner import ToolRunner


def get_classifier(request: Request) -> CommandClassifier:
    """Retrieve the CommandClassifier from app.state."""
    return request.app.state.classifier


def get_executor(request: Request) -> Executor:
    """Retrieve the Executor from app.state."""
    return request.app.state.executor


def get_planner(request: Request) -> Planner:
    """Retrieve the Planner from app.state."""
    return request.app.state.planner


def get_agent_router(request: Request) -> AgentRouter:
    """Retrieve the AgentRouter from app.state."""
    return request.app.state.agent_router


def get_tool_runner(request: Request) -> ToolRunner:
    """Retrieve the ToolRunner from app.state."""
    return request.app.state.tool_runner
