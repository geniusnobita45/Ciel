"""
Ciel — Parallel Executor

Executes independent tasks concurrently, with bounded parallelism.
Dependent tasks execute only after their dependencies complete.

Uses dependency layers: tasks in the same layer run in parallel,
layers execute sequentially.

Parallel ONLY when safe. Never parallelizes dependent tasks.

Phase 3.1 hardening:
- Exception recovery in run_with_semaphore — no silent task drops
- Status vocabulary normalisation via TASK_STATUS_TO_EXECUTION_STATUS
"""

from __future__ import annotations

import asyncio

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import TASK_STATUS_TO_EXECUTION_STATUS, TaskStatus
from config.settings import get_settings
from execution.tool_runner import ToolRunner
from state.state_manager import StateManager
from state.task_state import ExecutionStatus, TaskState
from utils.logger import get_logger

logger = get_logger("execution.parallel")


class ParallelExecutor:
    """
    Executes tasks in dependency layers with bounded concurrency.

    Layer 0: tasks with no dependencies → run in parallel
    Layer 1: tasks depending only on layer 0 → run in parallel
    ...

    Within each layer, concurrency is bounded by max_parallel_tasks.
    """

    def __init__(
        self,
        tool_runner: ToolRunner,
        max_parallel: int | None = None,
    ) -> None:
        self._tool_runner = tool_runner
        self._max_parallel = max_parallel or get_settings().max_parallel_tasks

    async def execute(
        self,
        state_manager: StateManager,
        task_payloads: dict[str, TaskPayload],
    ) -> list[dict]:
        """
        Execute tasks in dependency layers with bounded parallelism.

        Args:
            state_manager: Fully registered StateManager with validated graph.
            task_payloads: Mapping of task_state.id → TaskPayload.

        Returns:
            Ordered list of per-task result dicts (in task priority order).
        """
        layers = state_manager.get_dependency_layers()
        all_results: dict[str, dict] = {}

        logger.info(
            "parallel_execution_started",
            layer_count=len(layers),
            layers=[[tid for tid in layer] for layer in layers],
        )

        for layer_idx, layer_task_ids in enumerate(layers):
            # Filter to only pending tasks in this layer
            pending_ids = [
                tid for tid in layer_task_ids
                if state_manager.get_task(tid).status == ExecutionStatus.PENDING
            ]

            if not pending_ids:
                # All tasks in this layer are blocked/skipped
                for tid in layer_task_ids:
                    task_state = state_manager.get_task(tid)
                    all_results[tid] = self._build_result_dict(
                        task_state, None
                    )
                continue

            logger.info(
                "parallel_layer_started",
                layer=layer_idx,
                tasks=pending_ids,
                task_count=len(pending_ids),
            )

            # Execute layer tasks with bounded concurrency
            semaphore = asyncio.Semaphore(self._max_parallel)

            async def run_with_semaphore(
                tid: str,
            ) -> tuple[str, ExecutionResult | None, Exception | None]:
                """
                Phase 3.1: Always returns (tid, result, exception).
                Never raises. Exception is captured and returned alongside tid
                so the caller can transition state and block dependents.
                """
                async with semaphore:
                    task_state = state_manager.get_task(tid)
                    if task_state.status != ExecutionStatus.PENDING:
                        return tid, None, None

                    payload = task_payloads[tid]
                    try:
                        result = await self._tool_runner.run(
                            task_payload=payload,
                            task_state=task_state,
                            state_manager=state_manager,
                        )
                        return tid, result, None
                    except Exception as exc:
                        # Phase 3.1: capture exception, never propagate
                        logger.error(
                            "parallel_task_exception_captured",
                            task_id=tid,
                            task=task_state.task,
                            layer=layer_idx,
                            error=str(exc),
                            error_type=type(exc).__name__,
                        )
                        return tid, None, exc

            # Run all pending tasks in this layer concurrently
            # return_exceptions=False because run_with_semaphore never raises
            layer_results = await asyncio.gather(
                *[run_with_semaphore(tid) for tid in pending_ids],
            )

            # Process results
            for tid, result, exc in layer_results:
                task_state = state_manager.get_task(tid)

                # Phase 3.1: Handle captured exceptions
                if exc is not None:
                    # Transition to terminal state — must respect valid transitions.
                    # If still PENDING (exception before ToolRunner started),
                    # use BLOCKED. If RUNNING/RETRYING, use FAILED.
                    if task_state.status not in (
                        ExecutionStatus.FAILED,
                        ExecutionStatus.TIMEOUT,
                        ExecutionStatus.BLOCKED,
                        ExecutionStatus.SKIPPED,
                        ExecutionStatus.SUCCESS,
                    ):
                        try:
                            if task_state.status == ExecutionStatus.PENDING:
                                target = ExecutionStatus.BLOCKED
                            else:
                                target = ExecutionStatus.FAILED
                            state_manager.transition(
                                tid,
                                target,
                                error=str(exc),
                                reason=f"Unhandled {type(exc).__name__} during execution.",
                            )
                        except Exception as trans_exc:
                            logger.error(
                                "parallel_transition_error",
                                task_id=tid,
                                error=str(trans_exc),
                            )

                    all_results[tid] = self._build_result_dict(
                        task_state, None
                    )

                    # Block dependents — critical for safety
                    blocked = state_manager.block_dependents(tid)
                    if blocked:
                        logger.warning(
                            "parallel_dependents_blocked",
                            failed_task=task_state.task,
                            blocked_count=len(blocked),
                        )
                    continue

                all_results[tid] = self._build_result_dict(
                    task_state, result
                )

                # Block dependents if failed
                if task_state.status in (
                    ExecutionStatus.FAILED,
                    ExecutionStatus.TIMEOUT,
                ):
                    blocked = state_manager.block_dependents(tid)
                    if blocked:
                        logger.warning(
                            "parallel_dependents_blocked",
                            failed_task=task_state.task,
                            blocked_count=len(blocked),
                        )

            # Build results for non-pending tasks in this layer
            for tid in layer_task_ids:
                if tid not in all_results:
                    task_state = state_manager.get_task(tid)
                    all_results[tid] = self._build_result_dict(
                        task_state, None
                    )

        # Return results sorted by priority
        all_tasks = state_manager.get_all_tasks()
        return [
            all_results.get(
                t.id,
                self._build_result_dict(t, None),
            )
            for t in all_tasks
        ]

    @staticmethod
    def _build_result_dict(
        task_state: TaskState,
        result: ExecutionResult | None,
    ) -> dict:
        """
        Build a standardised per-task result dict.

        Phase 3.1: Status is normalised to ExecutionStatus vocabulary
        via TASK_STATUS_TO_EXECUTION_STATUS mapping to eliminate
        divergence between step results and execution traces.
        """
        if result is not None:
            raw_status = result.status.value
            normalised_status = TASK_STATUS_TO_EXECUTION_STATUS.get(
                raw_status, raw_status,
            )
        else:
            normalised_status = task_state.status.value

        return {
            "task": task_state.task,
            "task_id": task_state.id,
            "status": normalised_status,
            "message": (
                result.message if result
                else f"Task {task_state.status}."
            ),
            "data": result.data if result else {},
            "error": result.error if result else task_state.error,
            "error_code": (
                result.error_code if result else None
            ),
            "duration_ms": result.duration_ms if result else 0,
            "retries": task_state.retries,
            "priority": task_state.priority,
        }
