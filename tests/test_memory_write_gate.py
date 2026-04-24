"""
Ciel — Phase 4.1 Tests: Memory Write Gate

Tests for:
A. Hard reject conditions (7 preconditions)
B. Accept conditions (valid single-step and multi-step)
C. C2 validation (single-step synthetic trace)
D. Router integration (timeout + exception safety)
E. H3 compliance (blocked/skipped → episodic)
F. C1 compliance (duplicate replay rejection)

Every test verifies a specific invariant from the
Phase 4.0.2 specification.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from memory.context import (
    MultiStepExecutionContext,
    SingleStepExecutionContext,
    SyntheticTransition,
)
from memory.schemas import (
    ALLOWED_MEMORY_STATUSES,
    MemoryRecord,
    MemoryType,
    PlanContext,
    derive_memory_id,
)
from memory.store import DuplicateMemoryError, MemoryStore
from memory.write_gate import (
    MemoryWriteGate,
    _assign_memory_type,
    _initial_confidence,
)


# ── Helpers ──────────────────────────────────────────────────

def _make_single_step_context(
    request_id: str = "req-001",
    original_command: str = "organize files",
    task_id: str = "t1",
    intent: str = "organize_files",
    status: str = "success",
    message: str = "Organized 42 files.",
    data: dict = None,
    error: str | None = None,
    error_code: str | None = None,
    duration_ms: int = 150,
) -> SingleStepExecutionContext:
    return SingleStepExecutionContext.from_execution(
        request_id=request_id,
        original_command=original_command,
        task_id=task_id,
        intent=intent,
        agent="os",
        skill="file_organizer",
        status=status,
        message=message,
        data=data or {"files_moved": 42},
        error=error,
        error_code=error_code,
        duration_ms=duration_ms,
    )


def _make_multi_step_context(
    request_id: str = "req-002",
    original_command: str = "organize and clean",
    results: list[dict] | None = None,
    task_states: list | None = None,
    transitions: list | None = None,
    task_payloads: dict | None = None,
) -> MultiStepExecutionContext:
    """Build a MultiStepExecutionContext with sensible defaults."""
    if results is None:
        results = [
            {"task_id": "t1", "task": "organize_files", "status": "success",
             "message": "Done", "data": {}, "duration_ms": 100},
            {"task_id": "t2", "task": "clean_temp", "status": "success",
             "message": "Done", "data": {}, "duration_ms": 80},
        ]

    # Build mock state_manager
    mock_sm = MagicMock()

    if task_states is None:
        ts1 = MagicMock()
        ts1.id = "t1"
        ts2 = MagicMock()
        ts2.id = "t2"
        task_states = [ts1, ts2]
    mock_sm.get_all_tasks.return_value = task_states

    if transitions is None:
        tr1 = MagicMock()
        tr1.task_id = "t1"
        tr1.from_status = "pending"
        tr1.to_status = "running"
        tr1.reason = "started"
        tr1.timestamp = datetime.now(timezone.utc)

        tr2 = MagicMock()
        tr2.task_id = "t1"
        tr2.from_status = "running"
        tr2.to_status = "success"
        tr2.reason = "done"
        tr2.timestamp = datetime.now(timezone.utc)

        tr3 = MagicMock()
        tr3.task_id = "t2"
        tr3.from_status = "pending"
        tr3.to_status = "running"
        tr3.reason = "started"
        tr3.timestamp = datetime.now(timezone.utc)

        tr4 = MagicMock()
        tr4.task_id = "t2"
        tr4.from_status = "running"
        tr4.to_status = "success"
        tr4.reason = "done"
        tr4.timestamp = datetime.now(timezone.utc)

        transitions = [tr1, tr2, tr3, tr4]
    mock_sm.get_transitions.return_value = transitions

    if task_payloads is None:
        p1 = MagicMock()
        p1.intent = "organize_files"
        p2 = MagicMock()
        p2.intent = "clean_temp"
        task_payloads = {"t1": p1, "t2": p2}

    return MultiStepExecutionContext.from_execution(
        request_id=request_id,
        original_command=original_command,
        state_manager=mock_sm,
        results=results,
        task_payloads=task_payloads,
    )


@pytest.fixture
async def store(tmp_path):
    """Provide a fresh MemoryStore for each test."""
    db_path = tmp_path / "test_memory.db"
    s = MemoryStore(db_path)
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
async def gate(store):
    """Provide a MemoryWriteGate backed by the test store."""
    return MemoryWriteGate(store)


# ═════════════════════════════════════════════════════════════
# SECTION A — HARD REJECT TESTS
# ═════════════════════════════════════════════════════════════


class TestRejectNonTerminalState:
    """Non-terminal states MUST NEVER enter memory."""

    def test_running_rejected(self, gate):
        ctx = _make_single_step_context(status="running")
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False
        assert any(
            "non_terminal_state" in r or "invalid_status" in r
            for r in decision.rejection_reasons
        )

    def test_retrying_rejected(self, gate):
        ctx = _make_single_step_context(status="retrying")
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False

    def test_pending_rejected(self, gate):
        ctx = _make_single_step_context(status="pending")
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False

    def test_multi_step_running_rejected(self, gate):
        results = [
            {"task_id": "t1", "task": "a", "status": "success",
             "message": "", "data": {}, "duration_ms": 0},
            {"task_id": "t2", "task": "b", "status": "running",
             "message": "", "data": {}, "duration_ms": 0},
        ]
        ctx = _make_multi_step_context(results=results)
        decision = gate.validate_multi_step(ctx)
        assert decision.allowed is False
        assert any("non_terminal" in r for r in decision.rejection_reasons)


class TestRejectMissingTrace:
    """Tasks without trace evidence MUST be rejected."""

    def test_empty_trace_rejected(self, gate):
        ctx = _make_single_step_context()
        ctx.transitions = []  # Remove all traces
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False
        assert any("missing_trace" in r for r in decision.rejection_reasons)

    def test_multi_step_missing_trace_for_task(self, gate):
        """One task has no trace transitions → reject entire plan."""
        # Build context where t2 has no transitions
        tr1 = MagicMock()
        tr1.task_id = "t1"
        tr1.from_status = "pending"
        tr1.to_status = "success"
        tr1.timestamp = datetime.now(timezone.utc)

        # t2 has NO transitions at all
        ctx = _make_multi_step_context(transitions=[tr1])
        decision = gate.validate_multi_step(ctx)
        assert decision.allowed is False
        assert any("missing_trace" in r for r in decision.rejection_reasons)


class TestRejectNullTimestamp:
    """Trace entries with null timestamps MUST be rejected."""

    def test_null_timestamp_rejected(self, gate):
        ctx = _make_single_step_context()
        # Replace transition with one that has None timestamp
        ctx.transitions = [
            SyntheticTransition(
                task_id="t1",
                from_status="pending",
                to_status="success",
                timestamp=None,
                reason="",
            ),
        ]
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False
        assert any(
            "missing_timestamp" in r for r in decision.rejection_reasons
        )

    def test_multi_step_null_timestamp_rejected(self, gate):
        tr = MagicMock()
        tr.task_id = "t1"
        tr.from_status = "pending"
        tr.to_status = "success"
        tr.timestamp = None

        tr2 = MagicMock()
        tr2.task_id = "t2"
        tr2.from_status = "pending"
        tr2.to_status = "success"
        tr2.timestamp = datetime.now(timezone.utc)

        ctx = _make_multi_step_context(transitions=[tr, tr2])
        decision = gate.validate_multi_step(ctx)
        assert decision.allowed is False
        assert any(
            "missing_timestamp" in r for r in decision.rejection_reasons
        )


class TestRejectInvalidStatusVocabulary:
    """Un-normalized status values MUST be rejected by the gate.

    Note: SingleStepExecutionContext.from_execution() normalises upstream
    (e.g., 'error' → 'failed'). These tests bypass the builder to verify
    the gate's own validation rejects raw un-normalised values.
    """

    def test_error_status_rejected_at_gate(self, gate):
        """If un-normalized 'error' somehow reaches the gate → reject."""
        ctx = _make_single_step_context(status="success")
        # Bypass builder normalisation — inject raw un-normalized status
        ctx.final_status = "error"
        ctx.transitions = [
            SyntheticTransition(
                task_id="t1", from_status="pending",
                to_status="error", timestamp=datetime.now(timezone.utc),
                reason="",
            ),
        ]
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False
        assert any(
            "invalid_status" in r for r in decision.rejection_reasons
        )

    def test_permission_denied_rejected_at_gate(self, gate):
        """If un-normalized 'permission_denied' reaches gate → reject."""
        ctx = _make_single_step_context(status="success")
        ctx.final_status = "permission_denied"
        ctx.transitions = [
            SyntheticTransition(
                task_id="t1", from_status="pending",
                to_status="permission_denied",
                timestamp=datetime.now(timezone.utc), reason="",
            ),
        ]
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False

    def test_context_builder_normalizes_error(self):
        """Verify the context builder normalises 'error' → 'failed'."""
        ctx = _make_single_step_context(status="error")
        assert ctx.final_status == "failed"  # Normalised by builder

    def test_context_builder_normalizes_permission_denied(self):
        """Verify 'permission_denied' → 'failed' by builder."""
        ctx = _make_single_step_context(status="permission_denied")
        assert ctx.final_status == "failed"  # Normalised by builder

    def test_multi_step_error_status_rejected(self, gate):
        results = [
            {"task_id": "t1", "task": "a", "status": "error",
             "message": "", "data": {}, "duration_ms": 0},
            {"task_id": "t2", "task": "b", "status": "success",
             "message": "", "data": {}, "duration_ms": 0},
        ]
        ctx = _make_multi_step_context(results=results)
        decision = gate.validate_multi_step(ctx)
        assert decision.allowed is False


class TestRejectMissingRequestId:
    """Empty or whitespace-only request_id MUST be rejected."""

    def test_empty_request_id_rejected(self, gate):
        ctx = _make_single_step_context(request_id="")
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False
        assert any(
            "missing_request_id" in r for r in decision.rejection_reasons
        )

    def test_whitespace_request_id_rejected(self, gate):
        ctx = _make_single_step_context(request_id="   ")
        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False

    def test_multi_step_empty_request_id_rejected(self, gate):
        ctx = _make_multi_step_context(request_id="")
        decision = gate.validate_multi_step(ctx)
        assert decision.allowed is False


class TestRejectDuplicateMemoryId:
    """[C1] Duplicate memory_id rejected at DB level."""

    async def test_duplicate_rejected_by_store(self, gate, store):
        """Processing the same single-step twice → second rejected."""
        ctx = _make_single_step_context()

        # First write succeeds
        result1 = await gate.process_single_step(ctx)
        assert result1 is True

        # Second write — duplicate memory_id — rejected at DB level
        result2 = await gate.process_single_step(ctx)
        assert result2 is False

        # Only one record in store
        assert await store.count() == 1

    async def test_duplicate_does_not_corrupt(self, gate, store):
        """After duplicate rejection, original is untouched."""
        ctx = _make_single_step_context(message="Original write")
        await gate.process_single_step(ctx)

        ctx_dup = _make_single_step_context(message="Fraudulent overwrite")
        await gate.process_single_step(ctx_dup)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.execution_summary == "Original write"


# ═════════════════════════════════════════════════════════════
# SECTION B — ACCEPT TESTS
# ═════════════════════════════════════════════════════════════


class TestAcceptValidWrites:
    """Valid execution contexts MUST be accepted."""

    async def test_valid_single_step_accepted(self, gate, store):
        ctx = _make_single_step_context()
        result = await gate.process_single_step(ctx)
        assert result is True
        assert await store.count() == 1

    async def test_valid_multi_step_accepted(self, gate, store):
        ctx = _make_multi_step_context()
        result = await gate.process_multi_step(ctx)
        assert result is True
        # 2 task records + 1 plan record = 3
        assert await store.count() == 3

    async def test_failed_status_accepted(self, gate, store):
        ctx = _make_single_step_context(
            status="failed",
            message="File not found",
            error="FileNotFoundError",
            error_code="SKILL_EXECUTION_ERROR",
        )
        result = await gate.process_single_step(ctx)
        assert result is True

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.final_status == "failed"
        assert record.failure_reason == "FileNotFoundError"

    async def test_timeout_status_accepted(self, gate, store):
        ctx = _make_single_step_context(status="timeout")
        result = await gate.process_single_step(ctx)
        assert result is True

    async def test_blocked_status_accepted(self, gate, store):
        ctx = _make_single_step_context(status="blocked")
        result = await gate.process_single_step(ctx)
        assert result is True

    async def test_skipped_status_accepted(self, gate, store):
        ctx = _make_single_step_context(status="skipped")
        result = await gate.process_single_step(ctx)
        assert result is True

    async def test_all_terminal_states_accepted(self, gate, store):
        """Every allowed terminal status passes the write gate."""
        for i, status in enumerate(ALLOWED_MEMORY_STATUSES):
            ctx = _make_single_step_context(
                request_id=f"req-{i}",
                task_id=f"t{i}",
                status=status,
            )
            decision = gate.validate_single_step(ctx)
            assert decision.allowed is True, (
                f"Status '{status}' was rejected: {decision.rejection_reasons}"
            )


# ═════════════════════════════════════════════════════════════
# SECTION C — C2 VALIDATION
# ═════════════════════════════════════════════════════════════


class TestC2SingleStepTrace:
    """[C2] Single-step synthetic traces MUST be accepted."""

    async def test_synthetic_trace_accepted(self, gate, store):
        ctx = _make_single_step_context()
        assert ctx.trace_source == "single_step_synthetic"
        result = await gate.process_single_step(ctx)
        assert result is True

    async def test_trace_source_preserved_in_record(self, gate, store):
        ctx = _make_single_step_context()
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.trace_source == "single_step_synthetic"

    async def test_single_step_confidence_is_0_9(self, gate, store):
        """[C2] Single-step success → confidence 0.9, not 1.0."""
        ctx = _make_single_step_context()
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.confidence == 0.9
        assert record.confidence_basis == "single_step_synthetic"

    async def test_multi_step_confidence_is_1_0(self, gate, store):
        """Multi-step success with full trace → confidence 1.0."""
        ctx = _make_multi_step_context()
        await gate.process_multi_step(ctx)

        record = await store.get(derive_memory_id("req-002", "t1"))
        assert record.confidence == 1.0
        assert record.confidence_basis == "full_trace_verified"

    async def test_synthetic_trace_has_source_refs(self, gate, store):
        """Synthetic trace produces valid source_trace_refs."""
        ctx = _make_single_step_context()
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert len(record.source_trace_refs) > 0
        assert "t1:pending->success" in record.source_trace_refs[0]


# ═════════════════════════════════════════════════════════════
# SECTION D — H3 COMPLIANCE
# ═════════════════════════════════════════════════════════════


class TestH3MemoryTypeAssignment:
    """[H3] BLOCKED/SKIPPED → episodic, NEVER failure."""

    async def test_blocked_stored_as_episodic(self, gate, store):
        ctx = _make_single_step_context(
            status="blocked",
            error="Dependency failed",
        )
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.memory_type == "episodic"

    async def test_skipped_stored_as_episodic(self, gate, store):
        ctx = _make_single_step_context(status="skipped")
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.memory_type == "episodic"

    async def test_failed_stored_as_failure(self, gate, store):
        ctx = _make_single_step_context(
            status="failed",
            error="FileNotFoundError",
        )
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.memory_type == "failure"

    async def test_timeout_stored_as_failure(self, gate, store):
        ctx = _make_single_step_context(status="timeout")
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.memory_type == "failure"

    async def test_success_stored_as_episodic(self, gate, store):
        ctx = _make_single_step_context(status="success")
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.memory_type == "episodic"

    def test_assign_memory_type_coverage(self):
        """Direct unit test for _assign_memory_type."""
        assert _assign_memory_type("blocked") == "episodic"
        assert _assign_memory_type("skipped") == "episodic"
        assert _assign_memory_type("failed") == "failure"
        assert _assign_memory_type("timeout") == "failure"
        assert _assign_memory_type("success") == "episodic"


# ═════════════════════════════════════════════════════════════
# SECTION E — C3 PLAN CONTEXT
# ═════════════════════════════════════════════════════════════


class TestC3PlanContext:
    """[C3] Multi-step task records MUST have plan_context."""

    async def test_multi_step_records_have_plan_context(self, gate, store):
        ctx = _make_multi_step_context()
        await gate.process_multi_step(ctx)

        record = await store.get(derive_memory_id("req-002", "t1"))
        assert record.plan_context is not None
        assert record.plan_context.plan_request_id == "req-002"
        assert record.plan_context.total_steps == 2
        assert record.plan_context.plan_status == "success"

    async def test_single_step_records_have_no_plan_context(
        self, gate, store,
    ):
        ctx = _make_single_step_context()
        await gate.process_single_step(ctx)

        record = await store.get(derive_memory_id("req-001", "t1"))
        assert record.plan_context is None

    async def test_success_in_failed_plan_confidence_capped(
        self, gate, store,
    ):
        """[C3] Successful task in a failed plan → confidence 0.6."""
        results = [
            {"task_id": "t1", "task": "organize", "status": "success",
             "message": "Done", "data": {}, "duration_ms": 100},
            {"task_id": "t2", "task": "backup", "status": "failed",
             "message": "Error", "data": {}, "error": "disk full",
             "duration_ms": 50},
        ]
        ctx = _make_multi_step_context(results=results)
        await gate.process_multi_step(ctx)

        # Task t1 succeeded but plan failed
        record_t1 = await store.get(derive_memory_id("req-002", "t1"))
        assert record_t1.plan_context.plan_status == "failed"
        assert record_t1.confidence == 0.6
        assert record_t1.confidence_basis == "success_in_failed_plan"

    async def test_plan_level_record_created(self, gate, store):
        ctx = _make_multi_step_context()
        await gate.process_multi_step(ctx)

        plan_record = await store.get(f"mem::req-002::plan")
        assert plan_record is not None
        assert plan_record.is_plan_level is True
        assert plan_record.task_name == "multi_step_plan"


# ═════════════════════════════════════════════════════════════
# SECTION F — INITIAL CONFIDENCE
# ═════════════════════════════════════════════════════════════


class TestInitialConfidence:
    """Verify confidence assignment for all scenarios."""

    def test_success_full_trace(self):
        c, b = _initial_confidence("success", "state_manager_full", None)
        assert c == 1.0
        assert b == "full_trace_verified"

    def test_success_synthetic(self):
        c, b = _initial_confidence("success", "single_step_synthetic", None)
        assert c == 0.9
        assert b == "single_step_synthetic"

    def test_failed(self):
        c, b = _initial_confidence("failed", "state_manager_full", None)
        assert c == 0.8
        assert b == "failure_trace_verified"

    def test_blocked(self):
        c, b = _initial_confidence("blocked", "state_manager_full", None)
        assert c == 0.5
        assert b == "blocked_not_executed"

    def test_success_in_failed_plan(self):
        plan_ctx = PlanContext(
            plan_request_id="r",
            total_steps=3,
            completed_steps=1,
            plan_status="failed",
        )
        c, b = _initial_confidence("success", "state_manager_full", plan_ctx)
        assert c == 0.6
        assert b == "success_in_failed_plan"

    def test_success_in_successful_plan(self):
        plan_ctx = PlanContext(
            plan_request_id="r",
            total_steps=3,
            completed_steps=3,
            plan_status="success",
        )
        c, b = _initial_confidence("success", "state_manager_full", plan_ctx)
        # plan succeeded → not capped
        assert c == 1.0
        assert b == "full_trace_verified"


# ═════════════════════════════════════════════════════════════
# SECTION G — ROUTER INTEGRATION (TIMEOUT SAFETY)
# ═════════════════════════════════════════════════════════════


class TestRouterIntegration:
    """Verify memory write timeout safety in the API layer."""

    async def test_timeout_does_not_break_response(self):
        """If memory write times out, _try_memory_write eats the error."""
        from api.router import _try_memory_write

        async def slow_write():
            await asyncio.sleep(10)  # way past timeout

        # Patch settings to 0.1s timeout for fast test
        with patch(
            "api.router.get_settings",
            return_value=MagicMock(memory_write_timeout_seconds=0.1),
        ):
            # This must NOT raise
            await _try_memory_write("test-req-id", slow_write)

    async def test_exception_does_not_break_response(self):
        """If memory write raises, _try_memory_write eats the error."""
        from api.router import _try_memory_write

        async def crashing_write():
            raise RuntimeError("SQLite exploded")

        with patch(
            "api.router.get_settings",
            return_value=MagicMock(memory_write_timeout_seconds=0.5),
        ):
            # This must NOT raise
            await _try_memory_write("test-req-id", crashing_write)

    async def test_successful_write_completes(self):
        """Normal write completes within timeout."""
        from api.router import _try_memory_write

        write_called = False

        async def good_write():
            nonlocal write_called
            write_called = True

        with patch(
            "api.router.get_settings",
            return_value=MagicMock(memory_write_timeout_seconds=5.0),
        ):
            await _try_memory_write("test-req-id", good_write)

        assert write_called is True


# ═════════════════════════════════════════════════════════════
# SECTION H — MULTIPLE REJECTION REASONS
# ═════════════════════════════════════════════════════════════


class TestMultipleRejections:
    """Gate reports ALL failed preconditions, not just the first."""

    def test_multiple_reasons_reported(self, gate):
        """Context with multiple violations → all reported."""
        ctx = _make_single_step_context(
            request_id="",
            status="running",  # non-terminal AND invalid
        )
        ctx.transitions = []  # missing trace

        decision = gate.validate_single_step(ctx)
        assert decision.allowed is False
        assert len(decision.rejection_reasons) >= 3

    def test_multi_step_all_violations_reported(self, gate):
        results = [
            {"task_id": "t1", "task": "a", "status": "running",
             "message": "", "data": {}, "duration_ms": 0},
        ]
        ctx = _make_multi_step_context(
            request_id="",
            results=results,
        )
        decision = gate.validate_multi_step(ctx)
        assert decision.allowed is False
        assert len(decision.rejection_reasons) >= 2
