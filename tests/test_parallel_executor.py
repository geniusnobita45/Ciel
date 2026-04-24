"""
Ciel — Parallel Executor Tests

Verifies safe parallel execution, dependency layer enforcement,
bounded concurrency, and dependent blocking on failure.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import TaskStatus
from execution.parallel_executor import ParallelExecutor
from execution.tool_runner import ToolRunner
from state.state_manager import StateManager
from state.task_state import ExecutionStatus, TaskState


def _payload(task_id: str) -> TaskPayload:
    return TaskPayload(
        request_id="req-001",
        raw_command="test",
        intent="test",
        agent="os",
        skill="file_organizer",
        params={},
    )


def _success_result(task_id: str) -> ExecutionResult:
    return ExecutionResult(
        task_id=task_id,
        request_id="req-001",
        status=TaskStatus.SUCCESS,
        message="ok",
        data={"done": True},
    )


def _error_result(task_id: str) -> ExecutionResult:
    return ExecutionResult(
        task_id=task_id,
        request_id="req-001",
        status=TaskStatus.ERROR,
        message="failed",
        error="boom",
    )


class TestParallelExecution:
    """Tests for parallel execution of independent tasks."""

    async def test_independent_tasks_run_concurrently(self):
        """Two independent tasks should start at approximately the same time."""
        start_times: dict[str, float] = {}

        async def mock_run(*, task_payload, task_state, state_manager):
            start_times[task_state.id] = asyncio.get_event_loop().time()
            await asyncio.sleep(0.05)
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),
        ])

        par = ParallelExecutor(runner, max_parallel=4)
        results = await par.execute(
            mgr, {"t1": _payload("t1"), "t2": _payload("t2")}
        )

        assert len(results) == 2
        time_diff = abs(start_times["t1"] - start_times["t2"])
        assert time_diff < 0.5

    async def test_dependent_tasks_not_parallel(self):
        """Dependent tasks must run in separate layers (sequentially)."""
        call_order = []

        async def mock_run(*, task_payload, task_state, state_manager):
            call_order.append(task_state.id)
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
        ])

        par = ParallelExecutor(runner, max_parallel=4)
        results = await par.execute(
            mgr, {"t1": _payload("t1"), "t2": _payload("t2")}
        )

        assert call_order == ["t1", "t2"]

    async def test_failure_blocks_later_layers(self):
        """Failure in layer 0 blocks dependent tasks in layer 1."""
        async def mock_run(*, task_payload, task_state, state_manager):
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            if task_state.task == "a":
                state_manager.transition(task_state.id, ExecutionStatus.FAILED, error="boom")
                return _error_result(task_state.id)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
        ])

        par = ParallelExecutor(runner, max_parallel=4)
        results = await par.execute(
            mgr, {"t1": _payload("t1"), "t2": _payload("t2")}
        )

        assert mgr.get_task("t2").status == ExecutionStatus.BLOCKED


class TestBoundedConcurrency:
    """Tests for bounded parallelism."""

    async def test_respects_max_parallel(self):
        """Concurrency should respect the max_parallel limit."""
        concurrent_count = 0
        max_concurrent = 0

        async def mock_run(*, task_payload, task_state, state_manager):
            nonlocal concurrent_count, max_concurrent
            concurrent_count += 1
            max_concurrent = max(max_concurrent, concurrent_count)
            await asyncio.sleep(0.05)
            concurrent_count -= 1
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id=f"t{i}", task=f"task_{i}", priority=i)
            for i in range(1, 6)
        ])

        par = ParallelExecutor(runner, max_parallel=2)
        payloads = {f"t{i}": _payload(f"t{i}") for i in range(1, 6)}
        await par.execute(mgr, payloads)

        assert max_concurrent <= 2


class TestParallelDeterminism:
    """Tests for deterministic result ordering."""

    async def test_results_ordered_by_priority(self):
        async def mock_run(*, task_payload, task_state, state_manager):
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t3", task="c", priority=3),
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),
        ])

        par = ParallelExecutor(runner, max_parallel=4)
        payloads = {
            "t1": _payload("t1"),
            "t2": _payload("t2"),
            "t3": _payload("t3"),
        }
        results = await par.execute(mgr, payloads)

        priorities = [r["priority"] for r in results]
        assert priorities == [1, 2, 3]
