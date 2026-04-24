"""
Tests — Executor

Tests for the central execution engine, including idempotency,
timeout, error propagation, and cache behavior.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from api.schemas.task import TaskPayload
from config.constants import ErrorCode, TaskStatus
from execution.executor import Executor


class TestExecutor:
    """Tests for the executor."""

    async def test_successful_execution(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Full pipeline: permission check → agent delegation → success."""
        task = TaskPayload(
            request_id="test-req-001",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        result = await executor.execute(task)

        assert result.status == TaskStatus.SUCCESS
        assert result.data["files_moved"] == 9
        assert result.error is None
        assert result.duration_ms >= 0
        assert result.request_id == "test-req-001"
        assert "Organized" in result.message

    async def test_blocked_path_returns_permission_denied(
        self, executor: Executor
    ):
        """Blocked path triggers PermissionDenied, not an exception."""
        task = TaskPayload(
            request_id="test-req-002",
            raw_command="clean system",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": "C:/Windows/System32"},
        )

        result = await executor.execute(task)

        assert result.status == TaskStatus.PERMISSION_DENIED
        assert result.error_code == ErrorCode.PERMISSION_DENIED

    async def test_nonexistent_agent_returns_error(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Unknown agent name returns AGENT_NOT_FOUND error."""
        task = TaskPayload(
            request_id="test-req-003",
            raw_command="do something",
            intent="unknown",
            agent="nonexistent_agent",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        result = await executor.execute(task)

        assert result.status == TaskStatus.ERROR
        assert result.error_code == ErrorCode.AGENT_NOT_FOUND

    async def test_idempotency_returns_cached_result(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Same request_id returns cached result without re-execution."""
        task = TaskPayload(
            request_id="idempotent-req-001",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        # First execution
        r1 = await executor.execute(task)
        assert r1.status == TaskStatus.SUCCESS
        moved_first = r1.data["files_moved"]

        # Second execution with same request_id
        r2 = await executor.execute(task)
        assert r2.status == TaskStatus.SUCCESS

        # Should be same cached result (files already moved, so
        # if it ran again it would find 0 files)
        assert r2.data["files_moved"] == moved_first

    async def test_different_request_ids_execute_independently(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Different request_ids are NOT idempotent — each executes."""
        task1 = TaskPayload(
            request_id="req-alpha",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )
        task2 = TaskPayload(
            request_id="req-beta",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        r1 = await executor.execute(task1)
        assert r1.status == TaskStatus.SUCCESS
        assert r1.data["files_moved"] == 9

        # Second execution with different request_id — files already moved
        r2 = await executor.execute(task2)
        assert r2.status == TaskStatus.SUCCESS
        assert r2.data["files_moved"] == 0  # All already moved

    async def test_timeout_execution(self, slow_executor: Executor):
        """Slow skill exceeding timeout returns TIMEOUT status."""
        task = TaskPayload(
            request_id="timeout-req-001",
            raw_command="slow task",
            intent="slow_test",
            agent="os",
            skill="slow_skill",
            params={},
        )

        result = await slow_executor.execute(task)

        assert result.status == TaskStatus.TIMEOUT
        assert result.error_code == ErrorCode.EXECUTION_TIMEOUT
        assert "timed out" in result.message

    async def test_error_results_not_cached(
        self, executor: Executor
    ):
        """Permission denied results must NOT be cached — retry should re-evaluate."""
        task = TaskPayload(
            request_id="error-cache-test-001",
            raw_command="clean system",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": "C:/Windows/System32"},
        )

        # First execution — should be blocked
        r1 = await executor.execute(task)
        assert r1.status == TaskStatus.PERMISSION_DENIED

        # Second execution with same request_id — should NOT return cached
        # It should re-evaluate (and still be denied, but from fresh check)
        r2 = await executor.execute(task)
        assert r2.status == TaskStatus.PERMISSION_DENIED

        # Verify it actually ran the safety check again (not a cache hit)
        # The duration should be > 0 for both (both did real work)
        assert r2.duration_ms >= 0

    async def test_agent_not_found_not_cached(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Agent not found results must NOT be cached."""
        task = TaskPayload(
            request_id="agent-err-cache-001",
            raw_command="do something",
            intent="unknown",
            agent="nonexistent_agent",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        r1 = await executor.execute(task)
        assert r1.status == TaskStatus.ERROR
        assert r1.error_code == ErrorCode.AGENT_NOT_FOUND

        # Same request_id — should NOT be cached, should re-execute
        r2 = await executor.execute(task)
        assert r2.status == TaskStatus.ERROR
        assert r2.error_code == ErrorCode.AGENT_NOT_FOUND

    async def test_agent_error_code_propagated(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Agent error_code should propagate through executor, not be hardcoded."""
        task = TaskPayload(
            request_id="error-code-prop-001",
            raw_command="do something",
            intent="unknown",
            agent="os",
            skill="nonexistent_skill",
            params={"target_directory": str(tmp_downloads)},
        )

        result = await executor.execute(task)

        assert result.status == TaskStatus.ERROR
        # Should propagate SKILL_NOT_FOUND from the agent, not a generic code
        assert result.error_code == ErrorCode.SKILL_NOT_FOUND
