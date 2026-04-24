"""
Ciel — Sequential Executor Tests

Verifies ordered execution, dependency enforcement, failure stopping,
and blocked dependent behavior.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import TaskStatus
from execution.sequential_executor import SequentialExecutor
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
        error_code="SKILL_EXECUTION_ERROR",
    )


class TestSequentialSuccess:
    """Tests for successful sequential execution."""

    async def test_single_task_success(self):
        runner = AsyncMock(spec=ToolRunner)

        async def mock_run(*, task_payload, task_state, state_manager):
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS, result_data={"done": True})
            return _success_result(task_state.id)

        runner.run = mock_run

        mgr = StateManager()
        ts = TaskState(id="t1", task="a", priority=1)
        mgr.register_tasks([ts])

        seq = SequentialExecutor(runner)
        results = await seq.execute(mgr, {"t1": _payload("t1")})

        assert len(results) == 1
        assert results[0]["status"] == "success"

    async def test_two_tasks_in_order(self):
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

        seq = SequentialExecutor(runner)
        results = await seq.execute(
            mgr, {"t1": _payload("t1"), "t2": _payload("t2")}
        )

        assert call_order == ["t1", "t2"]
        assert all(r["status"] == "success" for r in results)


class TestSequentialFailureStopping:
    """Tests for failure handling and dependent blocking."""

    async def test_failure_blocks_dependents(self):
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

        seq = SequentialExecutor(runner)
        results = await seq.execute(
            mgr, {"t1": _payload("t1"), "t2": _payload("t2")}
        )

        assert results[0]["status"] == "failed"
        assert mgr.get_task("t2").status == ExecutionStatus.BLOCKED

    async def test_independent_task_still_executes(self):
        executed = []

        async def mock_run(*, task_payload, task_state, state_manager):
            executed.append(task_state.id)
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
            TaskState(id="t2", task="b", priority=2),  # no dependency
            TaskState(id="t3", task="c", dependencies=["a"], priority=3),
        ])

        seq = SequentialExecutor(runner)
        results = await seq.execute(
            mgr,
            {
                "t1": _payload("t1"),
                "t2": _payload("t2"),
                "t3": _payload("t3"),
            },
        )

        # t1 fails, t2 executes (independent), t3 blocked
        assert "t1" in executed
        assert "t2" in executed
        assert mgr.get_task("t3").status == ExecutionStatus.BLOCKED


class TestSequentialDeterminism:
    """Tests for deterministic execution ordering."""

    async def test_priority_order_maintained(self):
        call_order = []

        async def mock_run(*, task_payload, task_state, state_manager):
            call_order.append(task_state.priority)
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),
            TaskState(id="t3", task="c", priority=3),
        ])

        seq = SequentialExecutor(runner)
        await seq.execute(
            mgr,
            {"t1": _payload("t1"), "t2": _payload("t2"), "t3": _payload("t3")},
        )

        assert call_order == [1, 2, 3]

    async def test_result_includes_retry_count(self):
        async def mock_run(*, task_payload, task_state, state_manager):
            task_state.retries = 1
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([TaskState(id="t1", task="a", priority=1)])

        seq = SequentialExecutor(runner)
        results = await seq.execute(mgr, {"t1": _payload("t1")})

        assert results[0]["retries"] == 1
