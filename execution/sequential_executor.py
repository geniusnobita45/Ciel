"""
Ciel — Sequential Executor

Executes tasks in strict dependency order, one at a time.
On task failure, blocks all transitive dependents.

This is the default execution strategy.
Safe. Deterministic. Predictable.
"""

from __future__ import annotations

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import TASK_STATUS_TO_EXECUTION_STATUS, TaskStatus
from execution.tool_runner import ToolRunner
from state.state_manager import StateManager
from state.task_state import ExecutionStatus, TaskState
from utils.logger import get_logger

logger = get_logger("execution.sequential")


class SequentialExecutor:
    """
    Executes tasks one at a time in topological order.

    Responsibilities:
    1. Execute in dependency-safe order
    2. Before each task: verify all dependencies are SUCCESS
    3. On failure: block all transitive dependents
    4. Never execute a blocked or skipped task
    """

    def __init__(self, tool_runner: ToolRunner) -> None:
        self._tool_runner = tool_runner

    async def execute(
        self,
        state_manager: StateManager,
        task_payloads: dict[str, TaskPayload],
    ) -> list[dict]:
        """
        Execute all tasks sequentially in dependency order.

        Args:
            state_manager: Fully registered StateManager with validated graph.
            task_payloads: Mapping of task_state.id → TaskPayload.

        Returns:
            Ordered list of per-task result dicts.
        """
        execution_order = state_manager.get_execution_order()
        results: list[dict] = []

        logger.info(
            "sequential_execution_started",
            task_count=len(execution_order),
            order=execution_order,
        )

        for task_id in execution_order:
            task_state = state_manager.get_task(task_id)
            payload = task_payloads[task_id]

            # Skip non-pending tasks (blocked, skipped, etc.)
            if task_state.status != ExecutionStatus.PENDING:
                results.append(
                    self._build_result_dict(task_state, None)
                )
                continue

            # Verify dependencies are satisfied
            ready_ids = {t.id for t in state_manager.get_ready_tasks()}
            if task_id not in ready_ids:
                # Dependencies not met — should have been blocked already
                state_manager.transition(
                    task_id,
                    ExecutionStatus.BLOCKED,
                    reason="Dependencies not satisfied at execution time.",
                )
                results.append(
                    self._build_result_dict(task_state, None)
                )
                continue

            # Execute via ToolRunner
            result = await self._tool_runner.run(
                task_payload=payload,
                task_state=task_state,
                state_manager=state_manager,
            )

            results.append(
                self._build_result_dict(task_state, result)
            )

            # On failure: block all dependents
            if task_state.status in (
                ExecutionStatus.FAILED,
                ExecutionStatus.TIMEOUT,
            ):
                blocked = state_manager.block_dependents(task_id)
                if blocked:
                    logger.warning(
                        "dependents_blocked",
                        failed_task=task_state.task,
                        blocked_count=len(blocked),
                        blocked_ids=blocked,
                    )

        logger.info(
            "sequential_execution_completed",
            task_count=len(results),
            statuses=[r["status"] for r in results],
        )

        return results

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
