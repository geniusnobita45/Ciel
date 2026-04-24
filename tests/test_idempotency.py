"""
Tests — Idempotency Cache

Dedicated tests for idempotency edge cases: TTL expiry,
cache eviction at max_size, success-only caching, and
repeated request behavior.
"""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import patch

import pytest

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import ErrorCode, TaskStatus
from execution.executor import Executor, _IdempotencyCache


class TestIdempotencyCacheDirect:
    """Direct unit tests on the _IdempotencyCache class."""

    async def test_cache_stores_and_retrieves(self):
        """Basic put/get cycle works."""
        cache = _IdempotencyCache(max_size=10, ttl_seconds=60)

        result = ExecutionResult(
            task_id="task-1",
            request_id="req-1",
            status=TaskStatus.SUCCESS,
            message="OK",
        )

        await cache.put("req-1", result)
        cached = await cache.get("req-1")

        assert cached is not None
        assert cached.task_id == "task-1"
        assert cached.status == TaskStatus.SUCCESS

    async def test_cache_returns_none_for_missing(self):
        """Missing key returns None, not an error."""
        cache = _IdempotencyCache(max_size=10, ttl_seconds=60)
        assert await cache.get("nonexistent") is None

    async def test_cache_ttl_expiry(self):
        """Entries older than TTL are evicted on access."""
        cache = _IdempotencyCache(max_size=10, ttl_seconds=1)

        result = ExecutionResult(
            task_id="task-ttl",
            request_id="req-ttl",
            status=TaskStatus.SUCCESS,
            message="OK",
        )

        await cache.put("req-ttl", result)

        # Entry should exist immediately
        assert await cache.get("req-ttl") is not None

        # Patch time.monotonic to simulate TTL expiry
        original_monotonic = time.monotonic

        with patch("execution.executor.time.monotonic") as mock_mono:
            # Simulate 2 seconds later (TTL is 1s)
            mock_mono.return_value = original_monotonic() + 2.0
            expired = await cache.get("req-ttl")
            assert expired is None

    async def test_cache_eviction_at_max_size(self):
        """When cache reaches max_size, oldest entry is evicted."""
        cache = _IdempotencyCache(max_size=3, ttl_seconds=300)

        for i in range(3):
            result = ExecutionResult(
                task_id=f"task-{i}",
                request_id=f"req-{i}",
                status=TaskStatus.SUCCESS,
                message=f"Result {i}",
            )
            await cache.put(f"req-{i}", result)

        assert cache.size == 3

        # Add a 4th entry — should evict "req-0" (oldest)
        result_3 = ExecutionResult(
            task_id="task-3",
            request_id="req-3",
            status=TaskStatus.SUCCESS,
            message="Result 3",
        )
        await cache.put("req-3", result_3)

        assert cache.size == 3
        assert await cache.get("req-0") is None      # Evicted
        assert await cache.get("req-1") is not None   # Still there
        assert await cache.get("req-3") is not None   # Newest

    async def test_cache_update_existing_entry(self):
        """Updating an existing key refreshes the entry."""
        cache = _IdempotencyCache(max_size=10, ttl_seconds=60)

        result_v1 = ExecutionResult(
            task_id="task-up",
            request_id="req-up",
            status=TaskStatus.SUCCESS,
            message="Version 1",
        )
        result_v2 = ExecutionResult(
            task_id="task-up",
            request_id="req-up",
            status=TaskStatus.SUCCESS,
            message="Version 2",
        )

        await cache.put("req-up", result_v1)
        await cache.put("req-up", result_v2)

        cached = await cache.get("req-up")
        assert cached is not None
        assert cached.message == "Version 2"
        assert cache.size == 1  # No duplicates


class TestIdempotencyCacheIntegration:
    """Integration tests verifying idempotency through the full executor pipeline."""

    async def test_success_is_cached(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Successful execution result is cached and returned on replay."""
        task = TaskPayload(
            request_id="success-cache-001",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        r1 = await executor.execute(task)
        assert r1.status == TaskStatus.SUCCESS
        files_moved = r1.data["files_moved"]
        assert files_moved == 9

        # Second call: all files are already moved, but cache should
        # return the original result showing 9 files.
        r2 = await executor.execute(task)
        assert r2.status == TaskStatus.SUCCESS
        assert r2.data["files_moved"] == files_moved  # Cached, not re-executed

    async def test_permission_denied_not_cached(
        self, executor: Executor
    ):
        """Permission denied results are NOT cached."""
        task = TaskPayload(
            request_id="perm-deny-cache-001",
            raw_command="clean system",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": "C:/Windows/System32"},
        )

        r1 = await executor.execute(task)
        assert r1.status == TaskStatus.PERMISSION_DENIED

        # If it were cached, the executor would skip re-evaluation.
        # We verify it's NOT cached by checking the executor's internal cache.
        cached = await executor._idempotency_cache.get(task.request_id)
        assert cached is None

    async def test_agent_not_found_not_cached(
        self, executor: Executor, tmp_downloads: Path
    ):
        """Agent not found errors are NOT cached."""
        task = TaskPayload(
            request_id="anf-cache-001",
            raw_command="do something",
            intent="unknown",
            agent="ghost_agent",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )

        r1 = await executor.execute(task)
        assert r1.status == TaskStatus.ERROR
        assert r1.error_code == ErrorCode.AGENT_NOT_FOUND

        cached = await executor._idempotency_cache.get(task.request_id)
        assert cached is None

    async def test_timeout_not_cached(self, slow_executor: Executor):
        """Timeout results are NOT cached."""
        task = TaskPayload(
            request_id="timeout-cache-001",
            raw_command="slow task",
            intent="slow_test",
            agent="os",
            skill="slow_skill",
            params={},
        )

        r1 = await slow_executor.execute(task)
        assert r1.status == TaskStatus.TIMEOUT

        cached = await slow_executor._idempotency_cache.get(task.request_id)
        assert cached is None
