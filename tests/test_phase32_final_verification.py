"""
Ciel — Phase 3.2 Final Verification Sweep

Adversarial, injection, replay, stress, contract, and determinism tests.
This is the final gate before Phase 4 Memory Layer.

Goal: Prove the system is safe enough to REMEMBER what it does.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest

from api.schemas.task import ExecutionResult, TaskPayload
from config.constants import TASK_STATUS_TO_EXECUTION_STATUS, TaskStatus
from execution.executor import Executor
from execution.parallel_executor import ParallelExecutor
from execution.sequential_executor import SequentialExecutor
from execution.tool_runner import ToolRunner
from state.state_manager import StateManager
from state.task_state import ExecutionStatus, TaskState


# ── Helpers ──────────────────────────────────────────────────

def _payload(request_id: str = "req-001") -> TaskPayload:
    return TaskPayload(
        request_id=request_id,
        raw_command="test command",
        intent="test_intent",
        agent="os",
        skill="file_organizer",
        params={},
    )


def _success_result(task_id: str = "t1") -> ExecutionResult:
    return ExecutionResult(
        task_id=task_id,
        request_id="req-001",
        status=TaskStatus.SUCCESS,
        message="ok",
        data={"done": True},
        duration_ms=50,
    )


def _error_result(task_id: str = "t1") -> ExecutionResult:
    return ExecutionResult(
        task_id=task_id,
        request_id="req-001",
        status=TaskStatus.ERROR,
        message="failed",
        error="boom",
        error_code="SKILL_EXECUTION_ERROR",
        duration_ms=50,
    )


# ═════════════════════════════════════════════════════════════
# SECTION 1: END-TO-END ADVERSARIAL COMMAND TESTING
# ═════════════════════════════════════════════════════════════


class TestAdversarialCommands:
    """
    Real commands through full API path.
    Tests decomposition edge cases, strict rejection, and stability.
    """

    async def test_clean_downloads_single_step(self, client):
        """Standard single-step must succeed with full contract."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads", "request_id": "adv-001"},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "success"
        assert d["request_id"] == "adv-001"
        assert "files_moved" in d["data"]
        assert "execution_trace" not in d["data"]

    async def test_multi_step_valid(self, client):
        """Multi-step valid commands both execute."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "adv-002",
            },
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["is_multi_step"] is True
        assert d["data"]["total_steps"] == 2
        assert d["data"]["completed_steps"] == 2

    async def test_valid_and_invalid_strict_rejection(self, client):
        """One valid + one invalid → ENTIRE plan rejected (strict mode)."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and hack the mainframe",
                "request_id": "adv-003",
            },
        )
        assert r.status_code == 400
        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"
        # Must report BOTH valid and rejected
        assert len(detail["planning_details"]["valid_tasks"]) == 1
        assert len(detail["planning_details"]["rejected_tasks"]) == 1

    async def test_valid_and_dangerous_strict_rejection(self, client):
        """Valid + dangerous → strict rejection, no execution."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads then delete system32",
                "request_id": "adv-004",
            },
        )
        assert r.status_code == 400
        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"

    async def test_triple_identical_commands(self, client):
        """Three identical sub-commands → multi-step with three steps."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "organize files and organize files and organize files",
                "request_id": "adv-005",
            },
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["total_steps"] == 3

    async def test_triple_clean_downloads(self, client):
        """Repeated identical task with 'then' conjunction."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and then clean downloads and then clean downloads",
                "request_id": "adv-006",
            },
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["total_steps"] == 3
        assert d["data"]["is_multi_step"] is True

    async def test_and_and_and_malformed(self, client):
        """Malformed 'and and and' → should either reject or decompose empty."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "and and and",
                "request_id": "adv-007",
            },
        )
        # Must not succeed — either 400 (planning failed) or decompose to empty
        assert r.status_code == 400
        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"

    async def test_clean_and_and_clean_malformed(self, client):
        """Malformed double conjunction."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean and and clean", "request_id": "adv-008"},
        )
        # This is an edge case — the decomposer should handle it
        # Result should be deterministic (either 200 or 400, never 500)
        assert r.status_code in (200, 400)

    async def test_empty_command(self, client):
        """Empty command string → validation error or planning rejection."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "", "request_id": "adv-009"},
        )
        # Pydantic validation should catch empty command
        assert r.status_code in (400, 422)

    async def test_whitespace_only_command(self, client):
        """Whitespace-only command → should not succeed."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "   ", "request_id": "adv-010"},
        )
        assert r.status_code in (400, 422)

    async def test_uppercase_command(self, client):
        """UPPERCASE → classifier should handle case-insensitively."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "CLEAN DOWNLOADS", "request_id": "adv-011"},
        )
        # Should succeed — case insensitive classification
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "success"

    async def test_mixed_case_command(self, client):
        """Mixed case → deterministic result."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "cLeAn DoWnLoAdS", "request_id": "adv-012"},
        )
        assert r.status_code == 200

    async def test_extra_spaces_command(self, client):
        """Extra spacing → decomposer must handle."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "  clean   downloads  ",
                "request_id": "adv-013",
            },
        )
        assert r.status_code == 200

    async def test_no_execution_on_rejection(self, client):
        """Rejected plan must show completed_steps = 0 (or no steps at all)."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "hack mainframe and nuke servers",
                "request_id": "adv-014",
            },
        )
        assert r.status_code == 400
        # No `data.steps` should exist — nothing was executed
        detail = r.json()["detail"]
        assert "steps" not in detail or detail.get("steps") is None


# ═════════════════════════════════════════════════════════════
# SECTION 2: FAILURE INJECTION TESTING
# ═════════════════════════════════════════════════════════════


class TestFailureInjection:
    """
    Artificially force failures and verify system safety.
    """

    async def test_executor_runtime_error_caught(self):
        """ToolRunner catches executor RuntimeError, no propagation."""
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.side_effect = RuntimeError("executor crash")

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=0, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_payload(), ts, mgr)

        # Must not be stuck in RUNNING
        assert ts.status == ExecutionStatus.FAILED
        assert result.status == TaskStatus.ERROR
        assert "RuntimeError" in result.error

    async def test_executor_assertion_error_caught(self):
        """Even AssertionError (programming bug) must be caught."""
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.side_effect = AssertionError("invariant broken")

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=0, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_payload(), ts, mgr)
        assert ts.status == ExecutionStatus.FAILED

    async def test_executor_type_error_caught(self):
        """TypeError must be caught and state must be terminal."""
        mock_executor = AsyncMock(spec=Executor)
        mock_executor.execute.side_effect = TypeError("bad argument")

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts = TaskState(id="t1", task="test", max_retries=0, priority=1)
        mgr.register_tasks([ts])

        result = await runner.run(_payload(), ts, mgr)
        assert ts.status == ExecutionStatus.FAILED
        assert ts.status != ExecutionStatus.RUNNING

    async def test_parallel_one_crash_others_succeed(self):
        """One task crashes in parallel → others still complete."""
        async def mock_run(*, task_payload, task_state, state_manager):
            if task_state.task == "a":
                raise RuntimeError("crash")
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

        par = ParallelExecutor(runner, max_parallel=4)
        results = await par.execute(
            mgr,
            {
                "t1": _payload("t1"),
                "t2": _payload("t2"),
                "t3": _payload("t3"),
            },
        )

        assert mgr.get_task("t1").status in (
            ExecutionStatus.BLOCKED, ExecutionStatus.FAILED
        )
        assert mgr.get_task("t2").status == ExecutionStatus.SUCCESS
        assert mgr.get_task("t3").status == ExecutionStatus.SUCCESS
        # All tasks present in results
        assert len(results) == 3

    async def test_sequential_failure_blocks_chain(self):
        """Sequential failure → all dependents blocked."""
        async def mock_run(*, task_payload, task_state, state_manager):
            state_manager.transition(task_state.id, ExecutionStatus.RUNNING)
            if task_state.task == "a":
                state_manager.transition(
                    task_state.id, ExecutionStatus.FAILED, error="boom"
                )
                return _error_result(task_state.id)
            state_manager.transition(task_state.id, ExecutionStatus.SUCCESS)
            return _success_result(task_state.id)

        runner = AsyncMock(spec=ToolRunner)
        runner.run = mock_run

        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
            TaskState(id="t3", task="c", dependencies=["b"], priority=3),
        ])

        seq = SequentialExecutor(runner)
        results = await seq.execute(
            mgr,
            {"t1": _payload("t1"), "t2": _payload("t2"), "t3": _payload("t3")}
        )

        assert mgr.get_task("t1").status == ExecutionStatus.FAILED
        assert mgr.get_task("t2").status == ExecutionStatus.BLOCKED
        assert mgr.get_task("t3").status == ExecutionStatus.BLOCKED

    async def test_no_zombie_running_after_any_exception_type(self):
        """After ANY exception type, no task must remain RUNNING."""
        exceptions = [
            RuntimeError("crash"),
            ValueError("bad"),
            OSError("io error"),
            IndexError("out of bounds"),
            KeyError("missing"),
        ]

        for exc in exceptions:
            mock_executor = AsyncMock(spec=Executor)
            mock_executor.execute.side_effect = exc

            runner = ToolRunner(executor=mock_executor)
            mgr = StateManager()
            ts = TaskState(
                id=f"t-{type(exc).__name__}",
                task="test",
                max_retries=0,
                priority=1,
            )
            mgr.register_tasks([ts])

            await runner.run(_payload(), ts, mgr)

            assert ts.status != ExecutionStatus.RUNNING, (
                f"Zombie RUNNING after {type(exc).__name__}"
            )
            assert ts.status != ExecutionStatus.RETRYING, (
                f"Zombie RETRYING after {type(exc).__name__}"
            )


# ═════════════════════════════════════════════════════════════
# SECTION 3: IDEMPOTENCY REPLAY VALIDATION
# ═════════════════════════════════════════════════════════════


class TestIdempotencyReplay:
    """Verify idempotency under replay conditions."""

    async def test_same_request_id_same_result(self, client):
        """Same request_id → same result, no double execution."""
        body = {"command": "clean downloads", "request_id": "idem-001"}
        r1 = await client.post("/api/v1/execute", json=body)
        r2 = await client.post("/api/v1/execute", json=body)

        assert r1.status_code == 200
        assert r2.status_code == 200

        d1 = r1.json()
        d2 = r2.json()
        assert d1["data"]["files_moved"] == d2["data"]["files_moved"]
        assert d1["status"] == d2["status"]

    async def test_different_request_ids_separate_execution(self, client):
        """Different request_ids → separate executions."""
        r1 = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads", "request_id": "idem-002a"},
        )
        r2 = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads", "request_id": "idem-002b"},
        )
        assert r1.status_code == 200
        assert r2.status_code == 200

    async def test_step_request_ids_no_collision(self):
        """Step request_ids like req::step-1 and req::step-2 must not collide."""
        mock_executor = AsyncMock(spec=Executor)
        call_count = 0

        async def counting_execute(payload):
            nonlocal call_count
            call_count += 1
            return ExecutionResult(
                task_id=payload.task_id,
                request_id=payload.request_id,
                status=TaskStatus.SUCCESS,
                message="ok",
                data={"call": call_count},
                duration_ms=10,
            )

        mock_executor.execute.side_effect = counting_execute

        runner = ToolRunner(executor=mock_executor)
        mgr = StateManager()
        ts1 = TaskState(id="t1", task="a", max_retries=0, priority=1)
        ts2 = TaskState(id="t2", task="b", max_retries=0, priority=2)
        mgr.register_tasks([ts1, ts2])

        r1 = await runner.run(
            _payload("shared-req"), ts1, mgr
        )
        r2 = await runner.run(
            _payload("shared-req"), ts2, mgr
        )

        # Both must have executed (different step IDs)
        assert call_count == 2
        assert r1.status == TaskStatus.SUCCESS
        assert r2.status == TaskStatus.SUCCESS


# ═════════════════════════════════════════════════════════════
# SECTION 4: MULTI-STEP STRESS VALIDATION
# ═════════════════════════════════════════════════════════════


class TestMultiStepStress:
    """Tests with many repeated sub-commands in a single request."""

    async def test_10_step_execution(self, client):
        """10 identical sub-commands → 10 steps, all succeed."""
        parts = " and ".join(["clean downloads"] * 10)
        r = await client.post(
            "/api/v1/execute",
            json={"command": parts, "request_id": "stress-10"},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["total_steps"] == 10
        assert d["data"]["completed_steps"] == 10
        for step in d["data"]["steps"]:
            assert step["status"] == "success"

    async def test_15_step_execution(self, client):
        """15 identical sub-commands → 15 steps."""
        parts = " and ".join(["organize files"] * 15)
        r = await client.post(
            "/api/v1/execute",
            json={"command": parts, "request_id": "stress-15"},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["total_steps"] == 15
        assert d["data"]["completed_steps"] == 15

    async def test_20_step_execution(self, client):
        """20 identical sub-commands → 20 steps, no degradation."""
        parts = " and ".join(["clean downloads"] * 20)
        r = await client.post(
            "/api/v1/execute",
            json={"command": parts, "request_id": "stress-20"},
        )
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["total_steps"] == 20
        assert d["data"]["completed_steps"] == 20
        # Verify no duplicate task IDs
        task_ids = [s["task_id"] for s in d["data"]["steps"]]
        assert len(task_ids) == len(set(task_ids)), "Duplicate task IDs found!"

    async def test_stress_response_latency(self, client):
        """20 steps must complete within 30 seconds."""
        import time

        parts = " and ".join(["clean downloads"] * 20)
        start = time.monotonic()
        r = await client.post(
            "/api/v1/execute",
            json={"command": parts, "request_id": "stress-latency"},
        )
        elapsed = time.monotonic() - start

        assert r.status_code == 200
        assert elapsed < 30.0, f"20-step execution took {elapsed:.1f}s — too slow"

    async def test_stress_execution_trace_completeness(self, client):
        """All 10 steps must produce execution trace entries with timestamps."""
        parts = " and ".join(["clean downloads"] * 10)
        r = await client.post(
            "/api/v1/execute",
            json={"command": parts, "request_id": "stress-trace"},
        )
        assert r.status_code == 200
        d = r.json()

        trace = d["data"]["execution_trace"]
        assert len(trace) > 0

        # Every transition must have a timestamp
        for entry in trace:
            assert "timestamp" in entry
            dt = datetime.fromisoformat(entry["timestamp"])
            assert isinstance(dt, datetime)

        # Must have trace entries for all tasks
        traced_task_ids = {e["task_id"] for e in trace}
        step_task_ids = {s["task_id"] for s in d["data"]["steps"]}
        assert step_task_ids.issubset(traced_task_ids)

    async def test_stress_topological_order_stable(self, client):
        """Repeated same command → same step order every time."""
        parts = " and ".join(["clean downloads"] * 5)
        results = []
        for i in range(3):
            r = await client.post(
                "/api/v1/execute",
                json={"command": parts, "request_id": f"stress-order-{i}"},
            )
            assert r.status_code == 200
            results.append(r.json())

        # Compare step task names across runs
        for i in range(1, len(results)):
            assert (
                [s["task"] for s in results[0]["data"]["steps"]]
                == [s["task"] for s in results[i]["data"]["steps"]]
            ), "Step order is not deterministic!"


# ═════════════════════════════════════════════════════════════
# SECTION 5: GOLDEN API CONTRACT SNAPSHOTS
# ═════════════════════════════════════════════════════════════


class TestGoldenContractSnapshots:
    """
    Verify exact API response shapes.
    Phase 4 must never silently break these contracts.
    """

    async def test_golden_single_step_success(self, client):
        """Exact shape of single-step success response."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "clean downloads", "request_id": "golden-ss-001"},
        )
        d = r.json()

        # Top-level keys
        assert set(d.keys()) == {
            "request_id", "status", "message", "data", "error", "timestamp"
        }
        assert d["request_id"] == "golden-ss-001"
        assert d["status"] == "success"
        assert isinstance(d["message"], str) and len(d["message"]) > 0
        assert isinstance(d["data"], dict)
        assert d["error"] is None
        assert isinstance(d["timestamp"], str)

        # data keys
        assert "files_moved" in d["data"]
        assert isinstance(d["data"]["files_moved"], int)

    async def test_golden_multi_step_success(self, client):
        """Exact shape of multi-step success response."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "golden-ms-001",
            },
        )
        d = r.json()

        assert d["request_id"] == "golden-ms-001"
        assert d["status"] == "success"
        assert isinstance(d["data"], dict)

        # Multi-step data keys
        assert "steps" in d["data"]
        assert "total_steps" in d["data"]
        assert "completed_steps" in d["data"]
        assert "is_multi_step" in d["data"]
        assert "execution_trace" in d["data"]

        assert d["data"]["is_multi_step"] is True
        assert d["data"]["total_steps"] == 2
        assert d["data"]["completed_steps"] == 2

        # Step shape
        for step in d["data"]["steps"]:
            assert "task" in step
            assert "task_id" in step
            assert "status" in step
            assert "message" in step
            assert "data" in step
            assert "error" in step
            assert "error_code" in step
            assert "duration_ms" in step
            assert "retries" in step
            assert "priority" in step

        # Trace shape
        for entry in d["data"]["execution_trace"]:
            assert "task_id" in entry
            assert "from" in entry
            assert "to" in entry
            assert "reason" in entry
            assert "timestamp" in entry

    async def test_golden_strict_rejection(self, client):
        """Exact shape of strict-mode rejection response."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and hack mainframe",
                "request_id": "golden-rej-001",
            },
        )
        assert r.status_code == 400
        detail = r.json()["detail"]

        assert "request_id" in detail
        assert "status" in detail
        assert "message" in detail
        assert "error" in detail
        assert "planning_details" in detail

        assert detail["error"]["code"] == "PLANNING_FAILED"
        assert detail["error"]["layer"] == "planner"
        assert detail["error"]["recoverable"] is False

        pd = detail["planning_details"]
        assert "valid_tasks" in pd
        assert "rejected_tasks" in pd
        assert "total_steps" in pd

    async def test_golden_unknown_command(self, client):
        """Fully unknown command → planning rejection."""
        r = await client.post(
            "/api/v1/execute",
            json={"command": "deploy to mars", "request_id": "golden-unk-001"},
        )
        assert r.status_code == 400
        detail = r.json()["detail"]
        assert detail["error"]["code"] == "PLANNING_FAILED"


# ═════════════════════════════════════════════════════════════
# SECTION 6: LOGGING/OBSERVABILITY AUDIT
# ═════════════════════════════════════════════════════════════


class TestObservabilityAudit:
    """
    Verify that execution produces complete, reconstructable audit trails.
    """

    async def test_execution_trace_request_id_continuity(self, client):
        """All trace entries belong to tasks from the same request."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "obs-001",
            },
        )
        d = r.json()
        trace = d["data"]["execution_trace"]
        step_task_ids = {s["task_id"] for s in d["data"]["steps"]}

        for entry in trace:
            assert entry["task_id"] in step_task_ids, (
                f"Orphan trace entry: {entry['task_id']}"
            )

    async def test_trace_timestamps_monotonic(self, client):
        """Trace timestamps should be in chronological order per task."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "obs-002",
            },
        )
        d = r.json()
        trace = d["data"]["execution_trace"]

        # Group by task_id
        per_task: dict[str, list[str]] = {}
        for entry in trace:
            tid = entry["task_id"]
            per_task.setdefault(tid, []).append(entry["timestamp"])

        for tid, timestamps in per_task.items():
            parsed = [datetime.fromisoformat(t) for t in timestamps]
            for i in range(1, len(parsed)):
                assert parsed[i] >= parsed[i - 1], (
                    f"Non-monotonic timestamps for {tid}: {timestamps}"
                )

    async def test_every_step_has_duration(self, client):
        """Every step must report duration_ms >= 0."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "obs-003",
            },
        )
        d = r.json()
        for step in d["data"]["steps"]:
            assert "duration_ms" in step
            assert step["duration_ms"] >= 0

    async def test_trace_has_reason_for_every_transition(self, client):
        """Every trace entry must have a reason field (may be empty string)."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "obs-004",
            },
        )
        d = r.json()
        for entry in d["data"]["execution_trace"]:
            assert "reason" in entry


# ═════════════════════════════════════════════════════════════
# SECTION 7: DETERMINISM VALIDATION
# ═════════════════════════════════════════════════════════════


class TestDeterminism:
    """Same input → same plan → same order → same result structure."""

    async def test_planner_deterministic(self, planner):
        """Same command → identical plan every time."""
        from api.schemas.request import CommandRequest

        plans = []
        for _ in range(5):
            plan = planner.plan(CommandRequest(command="clean downloads"))
            plans.append(plan)

        for p in plans[1:]:
            assert len(p.tasks) == len(plans[0].tasks)
            for i in range(len(p.tasks)):
                assert p.tasks[i].task == plans[0].tasks[i].task
                assert p.tasks[i].agent == plans[0].tasks[i].agent
                assert p.tasks[i].skill == plans[0].tasks[i].skill
                assert p.tasks[i].priority == plans[0].tasks[i].priority

    async def test_multi_step_plan_deterministic(self, planner):
        """Multi-step decomposition is stable across runs."""
        from api.schemas.request import CommandRequest

        cmd = "clean downloads and organize files"
        plans = [
            planner.plan(CommandRequest(command=cmd)) for _ in range(5)
        ]

        for p in plans[1:]:
            assert p.total_steps == plans[0].total_steps
            for i in range(len(p.tasks)):
                assert p.tasks[i].task == plans[0].tasks[i].task
                assert p.tasks[i].priority == plans[0].tasks[i].priority

    async def test_response_schema_stable_across_runs(self, client):
        """Response keys must be identical across multiple runs."""
        keys_sets = []
        for i in range(3):
            r = await client.post(
                "/api/v1/execute",
                json={
                    "command": "clean downloads",
                    "request_id": f"determ-{i}",
                },
            )
            assert r.status_code == 200
            keys_sets.append(set(r.json().keys()))

        for ks in keys_sets[1:]:
            assert ks == keys_sets[0], "Response keys changed between runs!"


# ═════════════════════════════════════════════════════════════
# SECTION 8: MEMORY SAFETY — STATUS VOCABULARY FINAL CHECK
# ═════════════════════════════════════════════════════════════


class TestMemorySafety:
    """
    Final verification that execution outputs are safe for memory ingestion.
    No contradictory states. No missing timestamps. No ambiguous history.
    """

    async def test_no_error_status_in_steps(self, client):
        """Multi-step step statuses must never contain raw 'error'."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "memsafe-001",
            },
        )
        d = r.json()
        for step in d["data"]["steps"]:
            assert step["status"] != "error", (
                f"Raw 'error' in step status: {step}"
            )

    async def test_no_permission_denied_status_in_steps(self, client):
        """Step statuses must never contain raw 'permission_denied'."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "memsafe-002",
            },
        )
        d = r.json()
        for step in d["data"]["steps"]:
            assert step["status"] != "permission_denied", (
                f"Raw 'permission_denied' in step status: {step}"
            )

    async def test_trace_and_steps_use_same_vocabulary(self, client):
        """Step statuses and trace 'to' values use same set of terms."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "memsafe-003",
            },
        )
        d = r.json()

        valid_vocab = {
            "pending", "running", "success", "failed",
            "retrying", "skipped", "timeout", "blocked",
        }

        for step in d["data"]["steps"]:
            assert step["status"] in valid_vocab, (
                f"Step status '{step['status']}' outside vocab"
            )

        for entry in d["data"]["execution_trace"]:
            assert entry["to"] in valid_vocab, (
                f"Trace 'to' value '{entry['to']}' outside vocab"
            )
            assert entry["from"] in valid_vocab, (
                f"Trace 'from' value '{entry['from']}' outside vocab"
            )

    async def test_every_trace_has_timestamp(self, client):
        """Every trace entry must have ISO timestamp for memory timeline."""
        r = await client.post(
            "/api/v1/execute",
            json={
                "command": "clean downloads and organize files",
                "request_id": "memsafe-004",
            },
        )
        d = r.json()
        for entry in d["data"]["execution_trace"]:
            assert "timestamp" in entry
            # Must parse without error
            datetime.fromisoformat(entry["timestamp"])

    async def test_no_duplicate_task_ids_in_steps(self, client):
        """Multi-step must never produce duplicate task IDs."""
        parts = " and ".join(["clean downloads"] * 10)
        r = await client.post(
            "/api/v1/execute",
            json={"command": parts, "request_id": "memsafe-005"},
        )
        d = r.json()
        task_ids = [s["task_id"] for s in d["data"]["steps"]]
        assert len(task_ids) == len(set(task_ids)), (
            f"Duplicate task IDs: {task_ids}"
        )
