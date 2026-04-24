"""
Ciel — Tool Runner Tests

Verifies retry logic, timeout handling, state tracking,
and per-step request_id generation.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import ErrorCode, TaskStatus
from execution.executor import Executor
from execution.tool_runner import ToolRunner
from state.state_manager import StateManager
from state.task_state import ExecutionStatus, TaskState


def _make_payload(request_id: str = "req-001") -> TaskPayload:
    return TaskPayload(
        request_id=request_id,
        raw_command="test command",
        intent="test_intent",
        agent="os",
        skill="file_organizer",
        params={},
    )


def _make_result(
    status: TaskStatus = TaskStatus.SUCCESS,
    error: str | None = None,
    error_code: str | None = None,
) -> ExecutionResult:
    return ExecutionResult(
        task_id="test",
        request_id="req-001",
        status=status,
        message="test",
        data={"files_moved": 5},
        error=error,
        error_code=error_code,
    )


class TestToolRunnerSuccess:
    """Tests for successful execution path."""

    async def test_success_first_attempt(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.return_value = _make_result()

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=2, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_make_payload(), ts, mgr)

        assert result.status == TaskStatus.SUCCESS
        assert ts.status == ExecutionStatus.SUCCESS
        mock_executor.execute.assert_called_once()

    async def test_state_transitions_recorded(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.return_value = _make_result()

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", priority=1)
        mgr.register_tasks([ts])

        await runner.run(_make_payload(), ts, mgr)

        transitions = mgr.get_transitions()
        statuses = [(t.from_status, t.to_status) for t in transitions]
        assert (ExecutionStatus.PENDING, ExecutionStatus.RUNNING) in statuses
        assert (ExecutionStatus.RUNNING, ExecutionStatus.SUCCESS) in statuses


class TestToolRunnerRetry:
    """Tests for retry logic."""

    async def test_retries_on_error_then_succeeds(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.side_effect = [
            _make_result(TaskStatus.ERROR, error="transient"),
            _make_result(TaskStatus.SUCCESS),
        ]

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=2, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_make_payload(), ts, mgr)

        assert result.status == TaskStatus.SUCCESS
        assert ts.retries == 1
        assert mock_executor.execute.call_count == 2

    async def test_retries_exhausted_returns_failure(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.return_value = _make_result(
            TaskStatus.ERROR, error="persistent"
        )

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=1, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_make_payload(), ts, mgr)

        assert result.status == TaskStatus.ERROR
        assert ts.status == ExecutionStatus.FAILED
        assert ts.retries == 1
        assert mock_executor.execute.call_count == 2  # initial + 1 retry

    async def test_no_retry_when_max_retries_zero(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.return_value = _make_result(
            TaskStatus.ERROR, error="fail"
        )

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=0, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_make_payload(), ts, mgr)

        assert result.status == TaskStatus.ERROR
        assert ts.status == ExecutionStatus.FAILED
        mock_executor.execute.assert_called_once()

    async def test_permission_denied_not_retried(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.return_value = ExecutionResult(
            task_id="test",
            request_id="req-001",
            status=TaskStatus.PERMISSION_DENIED,
            message="blocked",
            error="blocked",
            error_code=ErrorCode.PERMISSION_DENIED,
        )

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=2, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_make_payload(), ts, mgr)

        assert ts.status == ExecutionStatus.FAILED
        mock_executor.execute.assert_called_once()  # no retries


class TestToolRunnerTimeout:
    """Tests for timeout handling."""

    async def test_timeout_retried_then_fails(self):
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.return_value = _make_result(
            TaskStatus.TIMEOUT, error="timed out"
        )

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=1, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_make_payload(), ts, mgr)

        assert result.status == TaskStatus.TIMEOUT
        assert ts.status == ExecutionStatus.TIMEOUT
        assert mock_executor.execute.call_count == 2


class TestStepRequestId:
    """Tests for per-step request_id generation."""

    def test_step_payload_has_unique_request_id(self):
        payload = _make_payload("original-req")
        step = ToolRunner._make_step_payload(payload, priority=2, attempt=0)
        assert step.request_id == "original-req::step-2"

    def test_retry_payload_has_retry_suffix(self):
        payload = _make_payload("original-req")
        step = ToolRunner._make_step_payload(payload, priority=1, attempt=2)
        assert step.request_id == "original-req::step-1::retry-2"

    def test_step_payload_preserves_fields(self):
        payload = _make_payload()
        step = ToolRunner._make_step_payload(payload, priority=1, attempt=0)
        assert step.intent == payload.intent
        assert step.agent == payload.agent
        assert step.skill == payload.skill
        assert step.params == payload.params
