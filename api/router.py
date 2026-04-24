"""
Ciel — API Router

Defines all HTTP endpoints for the Ciel system.
Phase 4 flow:
  Single-step:  Plan → Route → Executor → Memory Write (Phase 1 path)
  Multi-step:   Plan → Route → StateManager → SequentialExecutor
                → ToolRunner → Memory Write

  POST /execute  — Plan and execute a command
  GET  /health   — Health check

Phase 4 memory integration:
  [C1] Memory writes are synchronous within the request handler,
       with 500ms hard timeout. Never fire-and-forget.
  [C2] Single-step path builds synthetic execution context.
  Memory failure NEVER breaks execution response.
"""

from __future__ import annotations

import asyncio

import structlog
from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import (
    get_agent_router,
    get_executor,
    get_planner,
    get_tool_runner,
)
from api.schemas.request import CommandRequest
from api.schemas.response import CommandResponse, ErrorDetail
from config.constants import ERROR_HTTP_STATUS, ErrorCode, TaskStatus
from config.settings import get_settings
from core.planner.planner import Planner, PlanningError
from core.router.agent_router import AgentRouter, RoutingError
from execution.executor import Executor
from execution.sequential_executor import SequentialExecutor
from execution.tool_runner import ToolRunner
from state.state_manager import StateManager
from state.task_state import TaskState
from utils.logger import get_logger

logger = get_logger("api.router")

router = APIRouter()


# ── Memory Write Helper ─────────────────────────────────────

async def _try_memory_write(
    request_id: str,
    write_fn,
    *args,
) -> None:
    """[C1] Synchronous memory write with hard timeout.

    - 500ms max latency
    - Exception-safe: NEVER breaks execution response
    - Logs all failures with request_id
    - No fire-and-forget. No background task. No create_task().

    This function eats ALL exceptions. The execution result is
    already committed to the client — memory failure is a
    degradation, not a failure.
    """
    settings = get_settings()
    timeout = settings.memory_write_timeout_seconds

    try:
        await asyncio.wait_for(write_fn(*args), timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning(
            "memory_write_skipped",
            request_id=request_id,
            reason=f"Exceeded {timeout}s timeout",
        )
    except Exception as e:
        logger.warning(
            "memory_write_skipped",
            request_id=request_id,
            reason=f"{type(e).__name__}: {e}",
        )


# ── Endpoints ────────────────────────────────────────────────


@router.post(
    "/execute",
    response_model=CommandResponse,
    summary="Execute a command",
    description="Plan, route, and execute a natural-language command.",
    responses={
        400: {"description": "Unknown or unplannable command"},
        403: {"description": "Permission denied"},
        500: {"description": "Internal execution error"},
    },
)
async def execute_command(
    request: CommandRequest,
    planner: Planner = Depends(get_planner),
    agent_router: AgentRouter = Depends(get_agent_router),
    executor: Executor = Depends(get_executor),
    tool_runner: ToolRunner = Depends(get_tool_runner),
) -> CommandResponse:
    """
    Main entry point for all command execution.

    Single-step:  Plan → Route → Executor (backward compatible)
    Multi-step:   Plan → Route → StateManager → SequentialExecutor

    Phase 4: Memory write after execution, synchronous with timeout.
    """
    # Bind request_id to all downstream logs for this request
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request.request_id)

    logger.info(
        "request_received",
        command=request.command,
        source=request.source,
    )

    # ── Step 1: Plan ─────────────────────────────────────────
    try:
        plan = planner.plan(request)
    except PlanningError as e:
        logger.warning(
            "planning_rejected",
            command=request.command,
            rejected=[
                {"command": r.raw_command, "reason": r.reason}
                for r in e.plan.rejected
            ],
            valid_tasks=[t.task for t in e.plan.tasks],
        )
        raise HTTPException(
            status_code=ERROR_HTTP_STATUS[ErrorCode.PLANNING_FAILED],
            detail={
                "request_id": request.request_id,
                "status": TaskStatus.ERROR,
                "message": (
                    f"Cannot execute: {len(e.plan.rejected)} sub-task(s) "
                    f"failed validation. No tasks were executed."
                ),
                "error": {
                    "code": ErrorCode.PLANNING_FAILED,
                    "layer": "planner",
                    "detail": str(e),
                    "recoverable": False,
                },
                "planning_details": {
                    "valid_tasks": [
                        {"task": t.task, "skill": t.skill, "agent": t.agent}
                        for t in e.plan.tasks
                    ],
                    "rejected_tasks": [
                        {"command": r.raw_command, "reason": r.reason}
                        for r in e.plan.rejected
                    ],
                    "total_steps": e.plan.total_steps,
                },
            },
        )

    # ── Step 2: Route all tasks ──────────────────────────────
    resolved: list[tuple] = []  # (PlannedTask, TaskPayload)

    for planned_task in plan.tasks:
        try:
            task_payload = agent_router.resolve(
                planned_task, request.request_id
            )
        except RoutingError as e:
            logger.error(
                "routing_failed",
                task=planned_task.task,
                agent=planned_task.agent,
                skill=planned_task.skill,
                reason=e.reason,
            )
            raise HTTPException(
                status_code=ERROR_HTTP_STATUS[ErrorCode.ROUTING_FAILED],
                detail={
                    "request_id": request.request_id,
                    "status": TaskStatus.ERROR,
                    "message": (
                        f"Routing failed for task '{planned_task.task}'."
                    ),
                    "error": {
                        "code": ErrorCode.ROUTING_FAILED,
                        "layer": "router",
                        "detail": e.reason,
                        "recoverable": False,
                    },
                },
            )
        resolved.append((planned_task, task_payload))

    # ── Step 3: Single-step — direct execution (Phase 1 path) ─
    if not plan.is_multi_step:
        _, single_payload = resolved[0]
        result = await executor.execute(single_payload)

        if result.status == TaskStatus.SUCCESS:
            response = CommandResponse(
                request_id=request.request_id,
                status=TaskStatus.SUCCESS,
                message=result.message,
                data=result.data,
            )

            # [C1][C2] Memory write — synchronous, timeout-protected
            await _try_memory_write_single_step(
                request, single_payload, result,
            )

            return response

        error_code_str = result.error_code or ErrorCode.INTERNAL_ERROR
        try:
            error_code_enum = ErrorCode(error_code_str)
        except ValueError:
            error_code_enum = ErrorCode.INTERNAL_ERROR
        http_status = ERROR_HTTP_STATUS.get(error_code_enum, 500)

        # Still write failed execution to memory
        await _try_memory_write_single_step(
            request, single_payload, result,
        )

        raise HTTPException(
            status_code=http_status,
            detail={
                "request_id": request.request_id,
                "status": result.status,
                "message": result.message or "Execution failed.",
                "error": {
                    "code": result.error_code or ErrorCode.INTERNAL_ERROR,
                    "layer": "executor",
                    "detail": result.error,
                    "recoverable": False,
                },
            },
        )

    # ── Step 4: Multi-step — Phase 3 execution system ────────
    settings = get_settings()

    # Build TaskStates and payload map
    task_states: list[TaskState] = []
    task_payloads: dict[str, TaskPayload] = {}  # task_state.id → TaskPayload

    for planned_task, task_payload in resolved:
        task_state = TaskState(
            id=task_payload.task_id,
            task=planned_task.task,
            dependencies=planned_task.depends_on,
            max_retries=settings.default_max_retries,
            timeout=settings.default_task_timeout_seconds,
            priority=planned_task.priority,
        )
        task_states.append(task_state)
        task_payloads[task_state.id] = task_payload

    # Register and validate dependency graph
    state_manager = StateManager()
    state_manager.register_tasks(task_states)

    # Execute sequentially with full state tracking
    seq_executor = SequentialExecutor(tool_runner)
    results = await seq_executor.execute(state_manager, task_payloads)

    # ── Step 5: Build aggregate response ─────────────────────
    # Phase 3.1: compare against normalised ExecutionStatus vocabulary
    completed = sum(
        1 for r in results if r["status"] == "success"
    )
    all_success = completed == len(results)

    overall_status = TaskStatus.SUCCESS if all_success else TaskStatus.ERROR
    overall_message = (
        f"Executed {completed}/{len(results)} step(s) successfully."
    )

    # Include execution audit trail
    transitions = state_manager.get_transitions()

    response = CommandResponse(
        request_id=request.request_id,
        status=overall_status,
        message=overall_message,
        data={
            "steps": results,
            "total_steps": len(results),
            "completed_steps": completed,
            "is_multi_step": True,
            "execution_trace": [
                {
                    "task_id": t.task_id,
                    "from": t.from_status,
                    "to": t.to_status,
                    "reason": t.reason,
                    "timestamp": t.timestamp.isoformat(),
                }
                for t in transitions
            ],
        },
    )

    # [C1] Memory write — synchronous, timeout-protected
    await _try_memory_write_multi_step(
        request, state_manager, results, task_payloads,
    )

    return response


# ── Memory Write Orchestrators ───────────────────────────────


async def _try_memory_write_single_step(
    request: CommandRequest,
    task_payload,
    result,
) -> None:
    """[C2] Build SingleStepExecutionContext and write to memory.

    Gracefully degrades if memory store is unavailable.
    """
    async def _do_write():
        from memory.context import SingleStepExecutionContext
        from memory.write_gate import MemoryWriteGate
        from memory.store import MemoryStore

        settings = get_settings()
        store = MemoryStore(settings.memory_db_path)

        try:
            await store.initialize()

            gate = MemoryWriteGate(store)

            context = SingleStepExecutionContext.from_execution(
                request_id=request.request_id,
                original_command=request.command,
                task_id=result.task_id,
                intent=task_payload.intent,
                agent=task_payload.agent,
                skill=task_payload.skill,
                status=result.status.value if hasattr(result.status, 'value') else str(result.status),
                message=result.message or "",
                data=result.data or {},
                error=result.error,
                error_code=result.error_code,
                duration_ms=result.duration_ms or 0,
            )

            await gate.process_single_step(context)
        finally:
            await store.close()

    await _try_memory_write(request.request_id, _do_write)


async def _try_memory_write_multi_step(
    request: CommandRequest,
    state_manager,
    results: list[dict],
    task_payloads: dict,
) -> None:
    """Build MultiStepExecutionContext and write to memory."""
    async def _do_write():
        from memory.context import MultiStepExecutionContext
        from memory.write_gate import MemoryWriteGate
        from memory.store import MemoryStore

        settings = get_settings()
        store = MemoryStore(settings.memory_db_path)

        try:
            await store.initialize()

            gate = MemoryWriteGate(store)

            context = MultiStepExecutionContext.from_execution(
                request_id=request.request_id,
                original_command=request.command,
                state_manager=state_manager,
                results=results,
                task_payloads=task_payloads,
            )

            await gate.process_multi_step(context)
        finally:
            await store.close()

    await _try_memory_write(request.request_id, _do_write)


@router.get(
    "/health",
    summary="Health check",
    description="Returns service health status.",
)
async def health_check() -> dict:
    """Simple health check endpoint."""
    from config.settings import get_settings

    settings = get_settings()
    return {
        "status": "ok",
        "name": settings.app_name,
        "version": settings.app_version,
    }
