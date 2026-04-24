"""
Ciel — Task State Tests

Verifies state model, valid transitions, and illegal transition prevention.
"""

from __future__ import annotations

import pytest

from state.task_state import (
    ExecutionStatus,
    StateTransition,
    TaskState,
    VALID_TRANSITIONS,
)


class TestExecutionStatus:
    """Tests for the ExecutionStatus enum."""

    def test_all_statuses_exist(self):
        expected = {
            "pending", "running", "success", "failed",
            "retrying", "skipped", "timeout", "blocked",
        }
        actual = {s.value for s in ExecutionStatus}
        assert actual == expected

    def test_terminal_states_have_no_transitions(self):
        for status in (
            ExecutionStatus.SUCCESS,
            ExecutionStatus.FAILED,
            ExecutionStatus.TIMEOUT,
            ExecutionStatus.BLOCKED,
            ExecutionStatus.SKIPPED,
        ):
            assert VALID_TRANSITIONS[status] == frozenset()

    def test_pending_can_transition_to_running(self):
        assert ExecutionStatus.RUNNING in VALID_TRANSITIONS[
            ExecutionStatus.PENDING
        ]

    def test_pending_can_transition_to_blocked(self):
        assert ExecutionStatus.BLOCKED in VALID_TRANSITIONS[
            ExecutionStatus.PENDING
        ]

    def test_running_can_transition_to_success(self):
        assert ExecutionStatus.SUCCESS in VALID_TRANSITIONS[
            ExecutionStatus.RUNNING
        ]

    def test_running_can_transition_to_retrying(self):
        assert ExecutionStatus.RETRYING in VALID_TRANSITIONS[
            ExecutionStatus.RUNNING
        ]

    def test_retrying_can_transition_to_running(self):
        assert ExecutionStatus.RUNNING in VALID_TRANSITIONS[
            ExecutionStatus.RETRYING
        ]


class TestTaskState:
    """Tests for the TaskState model."""

    def test_default_values(self):
        ts = TaskState(id="t1", task="test")
        assert ts.status == ExecutionStatus.PENDING
        assert ts.retries == 0
        assert ts.max_retries == 2
        assert ts.timeout == 30.0
        assert ts.started_at is None
        assert ts.completed_at is None
        assert ts.error is None
        assert ts.dependencies == []
        assert ts.result_data == {}

    def test_custom_values(self):
        ts = TaskState(
            id="t1",
            task="test",
            max_retries=5,
            timeout=60.0,
            dependencies=["dep1"],
            priority=3,
        )
        assert ts.max_retries == 5
        assert ts.timeout == 60.0
        assert ts.dependencies == ["dep1"]
        assert ts.priority == 3


class TestStateTransition:
    """Tests for the StateTransition audit record."""

    def test_transition_record(self):
        t = StateTransition(
            task_id="t1",
            from_status=ExecutionStatus.PENDING,
            to_status=ExecutionStatus.RUNNING,
            reason="started",
        )
        assert t.task_id == "t1"
        assert t.from_status == ExecutionStatus.PENDING
        assert t.to_status == ExecutionStatus.RUNNING
        assert t.reason == "started"
        assert t.timestamp is not None
