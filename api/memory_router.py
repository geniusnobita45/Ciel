"""
Ciel — Memory API Router (Phase 4.5)

Read-only API endpoints for CIEL's memory layer.
All endpoints use the RetrievalEngine which NEVER modifies data.

Endpoints:
1. GET  /memory/query          — Query memories by intent/type/confidence
2. GET  /memory/{memory_id}    — Get a single memory by ID
3. GET  /memory/failures/{intent} — Get failures for an intent
4. GET  /memory/pattern/{intent}  — Detect failure pattern
5. GET  /memory/contradictions/{memory_id} — Get contradictions
6. GET  /memory/request/{request_id} — Get all memories from a request

[H2] No endpoint modifies confidence.
All retrieval is observation, never mutation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from starlette.requests import Request

from memory.retrieval import (
    FailurePattern,
    RetrievalEngine,
    RetrievalResponse,
    RetrievalResult,
)
from memory.schemas import MemoryRecord
from utils.logger import get_logger

logger = get_logger("api.memory_router")


# ── Response Models ──────────────────────────────────────────

class MemoryRecordResponse(BaseModel):
    """Single memory record response."""

    memory_id: str
    version: int
    request_id: str
    task_id: str
    task_name: str
    intent: str
    original_command: str
    final_status: str
    execution_summary: str
    structured_outcome: dict[str, Any]
    failure_reason: str | None
    confidence: float
    confidence_basis: str
    memory_type: str
    created_at: str
    executed_at: str
    supersedes: str | None
    superseded_by: str | None
    contradiction_markers: list[str]
    stale: bool
    is_plan_level: bool

    @classmethod
    def from_record(cls, record: MemoryRecord) -> "MemoryRecordResponse":
        return cls(
            memory_id=record.memory_id,
            version=record.version,
            request_id=record.request_id,
            task_id=record.task_id,
            task_name=record.task_name,
            intent=record.intent,
            original_command=record.original_command,
            final_status=record.final_status,
            execution_summary=record.execution_summary,
            structured_outcome=record.structured_outcome,
            failure_reason=record.failure_reason,
            confidence=record.confidence,
            confidence_basis=record.confidence_basis,
            memory_type=record.memory_type,
            created_at=record.created_at.isoformat(),
            executed_at=record.executed_at.isoformat(),
            supersedes=record.supersedes,
            superseded_by=record.superseded_by,
            contradiction_markers=record.contradiction_markers,
            stale=record.stale,
            is_plan_level=record.is_plan_level,
        )


class RetrievalResultResponse(BaseModel):
    """Single retrieval result with relevance scoring."""

    record: MemoryRecordResponse
    relevance_score: float
    confidence_recomputed: float
    confidence_basis: str
    is_contradicted: bool
    is_from_failed_plan: bool

    @classmethod
    def from_result(cls, result: RetrievalResult) -> "RetrievalResultResponse":
        return cls(
            record=MemoryRecordResponse.from_record(result.record),
            relevance_score=round(result.relevance_score, 4),
            confidence_recomputed=round(
                result.confidence_recomputed.confidence, 4,
            ),
            confidence_basis=result.confidence_recomputed.basis,
            is_contradicted=result.is_contradicted,
            is_from_failed_plan=result.is_from_failed_plan,
        )


class QueryResponse(BaseModel):
    """Response for memory query endpoint."""

    results: list[RetrievalResultResponse]
    total_found: int
    query_intent: str | None
    query_memory_type: str | None
    has_contradictions: bool
    has_failures: bool


class FailurePatternResponse(BaseModel):
    """Response for failure pattern detection."""

    intent: str
    failure_count: int
    last_failure_at: str | None
    failure_reasons: list[str]
    has_recent_success: bool
    recommendation: str

    @classmethod
    def from_pattern(cls, p: FailurePattern) -> "FailurePatternResponse":
        return cls(
            intent=p.intent,
            failure_count=p.failure_count,
            last_failure_at=(
                p.last_failure_at.isoformat() if p.last_failure_at else None
            ),
            failure_reasons=p.failure_reasons,
            has_recent_success=p.has_recent_success,
            recommendation=p.recommendation,
        )


# ── Router ───────────────────────────────────────────────────

memory_router = APIRouter(prefix="/memory", tags=["Memory"])


def _get_retrieval_engine(request) -> RetrievalEngine:
    """Dependency: get RetrievalEngine from app.state."""
    return request.app.state.retrieval_engine


# ── Endpoints ────────────────────────────────────────────────
# IMPORTANT: Specific routes MUST come before /{memory_id} catch-all.

@memory_router.get("/query", response_model=QueryResponse)
async def query_memories(
    request: Request,
    intent: str | None = Query(None, description="Filter by intent"),
    task_name: str | None = Query(None, description="Filter by task name"),
    memory_type: str | None = Query(None, description="Filter by memory type"),
    min_confidence: float = Query(
        0.0, ge=0.0, le=1.0, description="Minimum confidence threshold",
    ),
    include_superseded: bool = Query(
        False, description="Include superseded records",
    ),
    limit: int = Query(20, ge=1, le=100, description="Max results"),
) -> QueryResponse:
    """Query memories with filtering and relevance ranking.

    Results include recomputed confidence and relevance scores.
    [H2] No stored data is modified by this query.
    """
    engine: RetrievalEngine = request.app.state.retrieval_engine

    response = await engine.retrieve(
        intent=intent,
        task_name=task_name,
        memory_type=memory_type,
        min_confidence=min_confidence,
        include_superseded=include_superseded,
        limit=limit,
    )

    return QueryResponse(
        results=[
            RetrievalResultResponse.from_result(r)
            for r in response.results
        ],
        total_found=response.total_found,
        query_intent=response.query_intent,
        query_memory_type=response.query_memory_type,
        has_contradictions=response.has_contradictions,
        has_failures=response.has_failures,
    )


@memory_router.get(
    "/failures/{intent}",
    response_model=list[RetrievalResultResponse],
)
async def get_failures(
    request: Request,
    intent: str,
    limit: int = Query(10, ge=1, le=50),
) -> list[RetrievalResultResponse]:
    """Get failure memories for a specific intent."""
    engine: RetrievalEngine = request.app.state.retrieval_engine

    failures = await engine.retrieve_failures(intent, limit=limit)
    return [RetrievalResultResponse.from_result(r) for r in failures]


@memory_router.get("/pattern/{intent}")
async def detect_failure_pattern(
    request: Request,
    intent: str,
    window_hours: int = Query(24, ge=1, le=168),
):
    """Detect failure patterns for an intent.

    Returns pattern details if failures found, or a message if none.
    """
    engine: RetrievalEngine = request.app.state.retrieval_engine

    pattern = await engine.detect_failure_pattern(
        intent, window_hours=window_hours,
    )

    if pattern is None:
        return {"detail": "No failures detected", "intent": intent}

    return FailurePatternResponse.from_pattern(pattern).model_dump()


@memory_router.get(
    "/contradictions/{memory_id:path}",
    response_model=list[MemoryRecordResponse],
)
async def get_contradictions(
    request: Request,
    memory_id: str,
) -> list[MemoryRecordResponse]:
    """Get all records that contradict a given memory."""
    engine: RetrievalEngine = request.app.state.retrieval_engine

    contradicting = await engine.get_contradictions_for(memory_id)
    return [MemoryRecordResponse.from_record(r) for r in contradicting]


@memory_router.get(
    "/request/{request_id}",
    response_model=list[RetrievalResultResponse],
)
async def get_by_request(
    request: Request,
    request_id: str,
) -> list[RetrievalResultResponse]:
    """Get all memories from a specific request execution."""
    engine: RetrievalEngine = request.app.state.retrieval_engine

    results = await engine.retrieve_by_request(request_id)
    return [RetrievalResultResponse.from_result(r) for r in results]


# ── Catch-all: must be LAST to avoid shadowing specific routes ──

@memory_router.get(
    "/record/{memory_id:path}",
    response_model=MemoryRecordResponse,
)
async def get_memory(
    request: Request,
    memory_id: str,
) -> MemoryRecordResponse:
    """Get a single memory record by ID."""
    store = request.app.state.memory_store
    record = await store.get(memory_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Memory record '{memory_id}' not found",
        )

    return MemoryRecordResponse.from_record(record)

