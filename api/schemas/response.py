"""
Ciel — Response Schemas

Defines the contract for outgoing API responses to clients.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from config.constants import TaskStatus


class ErrorDetail(BaseModel):
    """Structured error information."""

    code: str = Field(..., description="Error code from ErrorCode enum.")
    layer: str = Field(..., description="Layer that produced the error.")
    detail: str = Field(..., description="Human-readable error explanation.")
    recoverable: bool = Field(
        default=False,
        description="Whether the client can retry.",
    )


class CommandResponse(BaseModel):
    """Standardised API response for all command executions."""

    request_id: str = Field(..., description="Echoed request ID.")
    status: TaskStatus = Field(..., description="Overall execution status.")
    message: str = Field(
        ...,
        description="Human-readable summary of the outcome.",
    )
    data: dict[str, Any] | None = Field(
        default=None,
        description="Execution result data.",
    )
    error: ErrorDetail | None = Field(
        default=None,
        description="Error details if status is not SUCCESS.",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Response timestamp.",
    )
