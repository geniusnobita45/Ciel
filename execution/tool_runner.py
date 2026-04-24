"""
Ciel — Tool Runner

Safe execution wrapper for individual tasks.
Adds retry logic and state tracking on top of the existing Executor.

Every task execution passes through the ToolRunner. No exceptions.

Phase 3.1 hardening:
- Exception safety net around executor.execute()
- Total wall-clock duration override on returned results
"""

from __future__ import annotations

import time

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import TaskStatus
from execution.executor import Executor
from state.state_manager import StateManager
from state.task_state import ExecutionStatus, TaskState
from utils.logger import get_logger

logger = get_logger("execution.tool_runner")

# Statuses that are safe to retry — never retry permission or routing failures.
_RETRYABLE_STATUSES: frozenset[TaskStatus] = frozenset({
    TaskStatus.ERROR,
    TaskStatus.TIMEOUT,
})


class ToolRunner:
    """
    Safe single-task execution with retry and state tracking.

    Wraps Executor.execute() and adds:
    1. Per-step request_id to avoid idempotency cache collisions
    2. Retry loop for recoverable failures
    3. State transitions via StateManager
    4. Structured execution logging
    5. Exception safety net — NEVER raises (Phase 3.1)
    6. Total wall-clock duration override (Phase 3.1)
    """

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def run(
        self,
        task_payload: TaskPayload,
        task_state: TaskState,
        state_manager: StateManager,
    ) -> ExecutionResult:
        """
        Execute a single task with retry and state tracking.

        Never raises. All failures are captured in the result and state.
        """
        start = time.perf_counter_ns()

        # Transition to RUNNING
        state_manager.transition(
            task_state.id,
            ExecutionStatus.RUNNING,
            reason="Execution started.",
        )

        last_result: ExecutionResult | None = None

        for attempt in range(task_state.max_retries + 1):
            is_retry = attempt > 0

            if is_retry:
                state_manager.transition(
                    task_state.id,
                    ExecutionStatus.RUNNING,
                    reason=f"Retry attempt {attempt}/{task_state.max_retries}.",
                )

            logger.info(
                "tool_runner_executing",
                task_id=task_state.id,
                task=task_state.task,
                attempt=attempt + 1,
                max_attempts=task_state.max_retries + 1,
            )

            # Generate step-specific request_id to avoid idempotency collisions
            step_payload = self._make_step_payload(
                task_payload, task_state.priority, attempt
            )

            # ── Phase 3.1: Exception safety net ──────────────
            try:
                result = await self._executor.execute(step_payload)
            except Exception as exc:
                duration_ms = (time.perf_counter_ns() - start) // 1_000_000
                error_msg = f"{type(exc).__name__}: {exc}"

                logger.error(
                    "tool_runner_executor_exception",
                    task_id=task_state.id,
                    task=task_state.task,
                    attempt=attempt + 1,
                    error=error_msg,
                    error_type=type(exc).__name__,
                    duration_ms=duration_ms,
                )

                # Transition to FAILED — must handle both RUNNING and RETRYING
                state_manager.transition(
                    task_state.id,
                    ExecutionStatus.FAILED,
                    error=error_msg,
                    reason=f"Executor raised {type(exc).__name__} on attempt {attempt + 1}.",
                )

                return ExecutionResult(
                    task_id=task_state.id,
                    request_id=task_payload.request_id,
                    status=TaskStatus.ERROR,
                    message=f"Internal execution error: {type(exc).__name__}",
                    error=error_msg,
                    error_code="INTERNAL_ERROR",
                    duration_ms=duration_ms,
                )
            # ── End exception safety net ─────────────────────

            last_result = result
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000

            # Success — record and return
            if result.status == TaskStatus.SUCCESS:
                state_manager.transition(
                    task_state.id,
                    ExecutionStatus.SUCCESS,
                    reason="Execution succeeded.",
                    result_data=result.data,
                )
                logger.info(
                    "tool_runner_success",
                    task_id=task_state.id,
                    task=task_state.task,
                    attempt=attempt + 1,
                    duration_ms=duration_ms,
                )
                # Phase 3.1: override duration_ms with total wall-clock
                return self._with_total_duration(result, duration_ms)

            # Timeout — map to TIMEOUT state
            if result.status == TaskStatus.TIMEOUT:
                if attempt < task_state.max_retries:
                    task_state.retries += 1
                    state_manager.transition(
                        task_state.id,
                        ExecutionStatus.RETRYING,
                        reason=f"Timeout on attempt {attempt + 1}.",
                    )
                    logger.warning(
                        "tool_runner_retrying",
                        task_id=task_state.id,
                        task=task_state.task,
                        attempt=attempt + 1,
                        reason="timeout",
                    )
                    continue

                state_manager.transition(
                    task_state.id,
                    ExecutionStatus.TIMEOUT,
                    error=result.error,
                    reason="All retry attempts exhausted (timeout).",
                )
                return self._with_total_duration(result, duration_ms)

            # Error — check if retryable
            if (
                result.status in _RETRYABLE_STATUSES
                and attempt < task_state.max_retries
            ):
                task_state.retries += 1
                state_manager.transition(
                    task_state.id,
                    ExecutionStatus.RETRYING,
                    reason=f"Recoverable error on attempt {attempt + 1}.",
                )
                logger.warning(
                    "tool_runner_retrying",
                    task_id=task_state.id,
                    task=task_state.task,
                    attempt=attempt + 1,
                    reason=result.error,
                )
                continue

            # Non-retryable failure or retries exhausted
            state_manager.transition(
                task_state.id,
                ExecutionStatus.FAILED,
                error=result.error,
                reason=(
                    f"Failed after {attempt + 1} attempt(s). "
                    f"Status: {result.status}."
                ),
            )
            logger.error(
                "tool_runner_failed",
                task_id=task_state.id,
                task=task_state.task,
                attempt=attempt + 1,
                error=result.error,
                duration_ms=duration_ms,
            )
            return self._with_total_duration(result, duration_ms)

        # Should not reach here, but safety fallback
        duration_ms = (time.perf_counter_ns() - start) // 1_000_000
        if last_result is not None:
            state_manager.transition(
                task_state.id,
                ExecutionStatus.FAILED,
                error=last_result.error,
                reason="All retry attempts exhausted.",
            )
            return self._with_total_duration(last_result, duration_ms)

        # Absolute fallback — should never happen
        fallback = ExecutionResult(
            task_id=task_state.id,
            request_id=task_payload.request_id,
            status=TaskStatus.ERROR,
            message="Tool runner reached unreachable state.",
            error="Internal tool runner error.",
            duration_ms=duration_ms,
        )
        state_manager.transition(
            task_state.id,
            ExecutionStatus.FAILED,
            error="Internal tool runner error.",
        )
        return fallback

    @staticmethod
    def _make_step_payload(
        original: TaskPayload,
        priority: int,
        attempt: int,
    ) -> TaskPayload:
        """
        Create a step-specific TaskPayload with a unique request_id.

        This prevents idempotency cache collisions between steps
        in the same multi-step plan, and between retry attempts.
        """
        step_request_id = f"{original.request_id}::step-{priority}"
        if attempt > 0:
            step_request_id = f"{step_request_id}::retry-{attempt}"

        return TaskPayload(
            request_id=step_request_id,
            raw_command=original.raw_command,
            intent=original.intent,
            agent=original.agent,
            skill=original.skill,
            params=original.params,
            confidence=original.confidence,
        )

    @staticmethod
    def _with_total_duration(
        result: ExecutionResult,
        total_duration_ms: int,
    ) -> ExecutionResult:
        """
        Return a copy of the result with duration_ms set to total wall-clock.

        Phase 3.1: Ensures reported duration includes all retry attempts,
        not just the last executor call.
        """
        return result.model_copy(update={"duration_ms": total_duration_ms})
