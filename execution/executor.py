"""
Ciel — Executor

The ONLY component that executes tasks.
Pipeline: Idempotency Check → Safety Check → Agent Resolution → Delegation → Result Wrapping.

No other component is allowed to run skills or agents directly.
"""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from typing import NamedTuple

from agents.registry import AgentNotFoundError, AgentRegistry
from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import (
    IDEMPOTENCY_CACHE_MAX_SIZE,
    IDEMPOTENCY_CACHE_TTL_SECONDS,
    ErrorCode,
    TaskStatus,
)
from config.settings import get_settings
from safety.permission_manager import PermissionDeniedError, PermissionManager
from utils.logger import get_logger

logger = get_logger("execution.executor")


class _CacheEntry(NamedTuple):
    """A single idempotency cache entry with a timestamp."""

    result: ExecutionResult
    created_at: float  # time.monotonic()


class _IdempotencyCache:
    """
    Async-safe, bounded, TTL-aware, in-memory cache for idempotent request tracking.

    Stores request_id → (ExecutionResult, created_at) for recently completed
    SUCCESSFUL requests only. Error results are never cached.

    Uses an OrderedDict with a max size to bound memory and TTL-based
    expiry to prevent stale entries on long-running servers.

    Extension point: Replace with Redis or a database-backed store
    for distributed deployments.
    """

    def __init__(
        self,
        max_size: int = IDEMPOTENCY_CACHE_MAX_SIZE,
        ttl_seconds: int = IDEMPOTENCY_CACHE_TTL_SECONDS,
    ) -> None:
        self._cache: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._lock = asyncio.Lock()

    async def get(self, request_id: str) -> ExecutionResult | None:
        """Return cached result if present and not expired, else None."""
        async with self._lock:
            entry = self._cache.get(request_id)
            if entry is None:
                return None

            # Check TTL expiry
            if (time.monotonic() - entry.created_at) > self._ttl_seconds:
                del self._cache[request_id]
                return None

            # Move to end (most recently accessed)
            self._cache.move_to_end(request_id)
            return entry.result

    async def put(self, request_id: str, result: ExecutionResult) -> None:
        """Store a result. Evicts oldest entry if at capacity."""
        async with self._lock:
            if request_id in self._cache:
                # Update existing entry
                self._cache.move_to_end(request_id)
                self._cache[request_id] = _CacheEntry(
                    result=result, created_at=time.monotonic()
                )
            else:
                if len(self._cache) >= self._max_size:
                    self._cache.popitem(last=False)  # Remove oldest
                self._cache[request_id] = _CacheEntry(
                    result=result, created_at=time.monotonic()
                )

    @property
    def size(self) -> int:
        """Return current cache size (for testing)."""
        return len(self._cache)


class _RequestLockManager:
    """
    Per-request-id lock manager.

    Ensures that only one execution runs per request_id at a time.
    Prevents the race condition where two concurrent requests with the
    same request_id both pass the idempotency cache check and both execute.

    Locks are created on demand and cleaned up after use to avoid
    unbounded memory growth.
    """

    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = {}
        self._refcounts: dict[str, int] = {}
        self._manager_lock = asyncio.Lock()

    async def acquire(self, request_id: str) -> None:
        """Get or create a lock for the request_id and acquire it."""
        async with self._manager_lock:
            if request_id not in self._locks:
                self._locks[request_id] = asyncio.Lock()
                self._refcounts[request_id] = 0
            self._refcounts[request_id] += 1
            lock = self._locks[request_id]

        await lock.acquire()

    async def release(self, request_id: str) -> None:
        """Release the lock and clean up if no other waiters."""
        async with self._manager_lock:
            lock = self._locks.get(request_id)
            if lock is not None:
                lock.release()
                self._refcounts[request_id] -= 1
                if self._refcounts[request_id] <= 0:
                    del self._locks[request_id]
                    del self._refcounts[request_id]


class Executor:
    """
    Central execution engine.

    Responsibilities:
    1. Acquire per-request-id lock to prevent duplicate concurrent execution
    2. Check idempotency cache for duplicate request_ids
    3. Run safety validation via PermissionManager
    4. Resolve the target agent via AgentRegistry
    5. Delegate task to agent.handle()
    6. Enforce execution timeout
    7. Cache SUCCESSFUL results only and return ExecutionResult
    """

    def __init__(
        self,
        agent_registry: AgentRegistry,
        permission_manager: PermissionManager,
    ) -> None:
        self._agent_registry = agent_registry
        self._permission_manager = permission_manager
        self._settings = get_settings()
        self._idempotency_cache = _IdempotencyCache(
            max_size=IDEMPOTENCY_CACHE_MAX_SIZE,
            ttl_seconds=IDEMPOTENCY_CACHE_TTL_SECONDS,
        )
        self._request_locks = _RequestLockManager()

    async def execute(self, task: TaskPayload) -> ExecutionResult:
        """
        Full execution pipeline.

        This method NEVER raises. All failures are captured in ExecutionResult.
        Only successful results are cached for idempotency.
        """
        # Acquire per-request-id lock to prevent concurrent duplicates
        await self._request_locks.acquire(task.request_id)
        try:
            return await self._execute_locked(task)
        finally:
            await self._request_locks.release(task.request_id)

    async def _execute_locked(self, task: TaskPayload) -> ExecutionResult:
        """Execute pipeline under per-request-id lock."""
        start = time.perf_counter_ns()

        # ── Step 0: Idempotency Check ────────────────────────
        cached = await self._idempotency_cache.get(task.request_id)
        if cached is not None:
            logger.info(
                "idempotent_cache_hit",
                request_id=task.request_id,
                task_id=task.task_id,
            )
            return cached

        # ── Step 1: Safety Validation ────────────────────────
        try:
            self._permission_manager.validate(task)
        except PermissionDeniedError as e:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            logger.warning(
                "execution_blocked_by_safety",
                task_id=task.task_id,
                request_id=task.request_id,
                reason=e.reason,
            )
            # Do NOT cache error results
            return ExecutionResult(
                task_id=task.task_id,
                request_id=task.request_id,
                status=TaskStatus.PERMISSION_DENIED,
                message=e.reason,
                error=e.reason,
                error_code=ErrorCode.PERMISSION_DENIED,
                duration_ms=duration_ms,
            )

        # ── Step 2: Resolve Agent ────────────────────────────
        try:
            agent = self._agent_registry.get(task.agent)
        except AgentNotFoundError as e:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            logger.error(
                "agent_not_found",
                task_id=task.task_id,
                request_id=task.request_id,
                agent=task.agent,
            )
            # Do NOT cache error results
            return ExecutionResult(
                task_id=task.task_id,
                request_id=task.request_id,
                status=TaskStatus.ERROR,
                message=str(e),
                error=str(e),
                error_code=ErrorCode.AGENT_NOT_FOUND,
                duration_ms=duration_ms,
            )

        # ── Step 3: Execute with Timeout ─────────────────────
        try:
            logger.info(
                "execution_started",
                task_id=task.task_id,
                request_id=task.request_id,
                agent=task.agent,
                skill=task.skill,
            )

            agent_result = await asyncio.wait_for(
                agent.handle(task),
                timeout=self._settings.execution_timeout_seconds,
            )

            duration_ms = (time.perf_counter_ns() - start) // 1_000_000

            logger.info(
                "execution_completed",
                task_id=task.task_id,
                request_id=task.request_id,
                status=agent_result.status,
                duration_ms=duration_ms,
            )

            result = ExecutionResult(
                task_id=task.task_id,
                request_id=task.request_id,
                status=agent_result.status,
                message=agent_result.message,
                data=agent_result.data,
                error=agent_result.error,
                error_code=(
                    agent_result.error_code
                    if agent_result.status == TaskStatus.ERROR
                    else None
                ),
                duration_ms=duration_ms,
            )

            # Only cache successful results
            if result.status == TaskStatus.SUCCESS:
                await self._idempotency_cache.put(task.request_id, result)

            return result

        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            msg = (
                f"Task '{task.task_id}' timed out after "
                f"{self._settings.execution_timeout_seconds}s."
            )
            logger.error(
                "execution_timeout",
                task_id=task.task_id,
                request_id=task.request_id,
            )
            # Do NOT cache timeout results
            return ExecutionResult(
                task_id=task.task_id,
                request_id=task.request_id,
                status=TaskStatus.TIMEOUT,
                message=msg,
                error=msg,
                error_code=ErrorCode.EXECUTION_TIMEOUT,
                duration_ms=duration_ms,
            )

        except Exception as e:
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            logger.error(
                "execution_unexpected_error",
                task_id=task.task_id,
                request_id=task.request_id,
                error=str(e),
                error_type=type(e).__name__,
            )
            # Do NOT cache error results
            return ExecutionResult(
                task_id=task.task_id,
                request_id=task.request_id,
                status=TaskStatus.ERROR,
                message="An unexpected error occurred during execution.",
                error=f"{type(e).__name__}: {e}",
                error_code=ErrorCode.INTERNAL_ERROR,
                duration_ms=duration_ms,
            )
