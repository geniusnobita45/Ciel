"""
Ciel — Request Schemas

Defines the contract for incoming client requests.
"""

from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, Field

from config.constants import CommandSource


class CommandRequest(BaseModel):
    """Incoming command from any source (API, voice, etc.)."""

    command: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Raw natural-language command string.",
        examples=["clean downloads", "organize downloads"],
    )
    source: CommandSource = Field(
        default=CommandSource.API,
        description="Origin of the command.",
    )
    request_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Client-supplied idempotency key; auto-generated if missing.",
    )
