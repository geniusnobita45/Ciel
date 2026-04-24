"""
Ciel — State Manager Tests

Verifies dependency graph validation, cycle detection, deadlock prevention,
state transitions, and execution ordering.
"""

from __future__ import annotations

import pytest

from state.state_manager import (
    InvalidDependencyGraph,
    InvalidTransition,
    StateManager,
)
from state.task_state import ExecutionStatus, TaskState


class TestRegistration:
    """Tests for task registration and graph validation."""

    def test_register_single_task(self):
        mgr = StateManager()
        mgr.register_tasks([TaskState(id="t1", task="a")])
        assert len(mgr.get_all_tasks()) == 1

    def test_register_multiple_tasks(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),
        ])
        assert len(mgr.get_all_tasks()) == 2

    def test_empty_registration_raises(self):
        mgr = StateManager()
        with pytest.raises(InvalidDependencyGraph, match="No tasks"):
            mgr.register_tasks([])

    def test_missing_dependency_raises(self):
        mgr = StateManager()
        with pytest.raises(InvalidDependencyGraph, match="not in the task graph"):
            mgr.register_tasks([
                TaskState(
                    id="t1", task="a", dependencies=["nonexistent"]
                ),
            ])


class TestCycleDetection:
    """Tests for cycle detection in dependency graphs."""

    def test_simple_cycle_detected(self):
        mgr = StateManager()
        with pytest.raises(InvalidDependencyGraph, match="Cycle"):
            mgr.register_tasks([
                TaskState(id="t1", task="a", dependencies=["b"]),
                TaskState(id="t2", task="b", dependencies=["a"]),
            ])

    def test_self_cycle_detected(self):
        mgr = StateManager()
        with pytest.raises(InvalidDependencyGraph, match="Cycle"):
            mgr.register_tasks([
                TaskState(id="t1", task="a", dependencies=["a"]),
            ])

    def test_three_node_cycle_detected(self):
        mgr = StateManager()
        with pytest.raises(InvalidDependencyGraph, match="Cycle"):
            mgr.register_tasks([
                TaskState(id="t1", task="a", dependencies=["c"]),
                TaskState(id="t2", task="b", dependencies=["a"]),
                TaskState(id="t3", task="c", dependencies=["b"]),
            ])

    def test_valid_chain_no_cycle(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
            TaskState(id="t3", task="c", dependencies=["b"], priority=3),
        ])
        order = mgr.get_execution_order()
        assert order == ["t1", "t2", "t3"]

    def test_diamond_dependency_no_cycle(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="root", priority=1),
            TaskState(id="t2", task="left", dependencies=["root"], priority=2),
            TaskState(id="t3", task="right", dependencies=["root"], priority=3),
            TaskState(
                id="t4", task="join",
                dependencies=["left", "right"], priority=4,
            ),
        ])
        order = mgr.get_execution_order()
        assert order[0] == "t1"  # root first
        assert order[-1] == "t4"  # join last


class TestStateTransitions:
    """Tests for state transition enforcement."""

    def test_valid_transition(self):
        mgr = StateManager()
        mgr.register_tasks([TaskState(id="t1", task="a")])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        assert mgr.get_task("t1").status == ExecutionStatus.RUNNING

    def test_invalid_transition_raises(self):
        mgr = StateManager()
        mgr.register_tasks([TaskState(id="t1", task="a")])
        with pytest.raises(InvalidTransition):
            mgr.transition("t1", ExecutionStatus.SUCCESS)

    def test_terminal_state_cannot_transition(self):
        mgr = StateManager()
        mgr.register_tasks([TaskState(id="t1", task="a")])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        mgr.transition("t1", ExecutionStatus.SUCCESS)
        with pytest.raises(InvalidTransition):
            mgr.transition("t1", ExecutionStatus.RUNNING)

    def test_audit_trail_recorded(self):
        mgr = StateManager()
        mgr.register_tasks([TaskState(id="t1", task="a")])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        mgr.transition("t1", ExecutionStatus.SUCCESS)
        trail = mgr.get_transitions()
        assert len(trail) == 2
        assert trail[0].from_status == ExecutionStatus.PENDING
        assert trail[0].to_status == ExecutionStatus.RUNNING
        assert trail[1].from_status == ExecutionStatus.RUNNING
        assert trail[1].to_status == ExecutionStatus.SUCCESS


class TestDependencyResolution:
    """Tests for get_ready_tasks and dependency checking."""

    def test_no_deps_all_ready(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),
        ])
        ready = mgr.get_ready_tasks()
        assert len(ready) == 2

    def test_unmet_deps_not_ready(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
        ])
        ready = mgr.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "t1"

    def test_met_deps_become_ready(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
        ])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        mgr.transition("t1", ExecutionStatus.SUCCESS)
        ready = mgr.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "t2"


class TestBlockDependents:
    """Tests for transitive dependent blocking."""

    def test_direct_dependent_blocked(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
        ])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        mgr.transition("t1", ExecutionStatus.FAILED)
        blocked = mgr.block_dependents("t1")
        assert "t2" in blocked
        assert mgr.get_task("t2").status == ExecutionStatus.BLOCKED

    def test_transitive_dependents_blocked(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
            TaskState(id="t3", task="c", dependencies=["b"], priority=3),
        ])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        mgr.transition("t1", ExecutionStatus.FAILED)
        blocked = mgr.block_dependents("t1")
        assert "t2" in blocked
        assert "t3" in blocked

    def test_independent_tasks_not_blocked(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),  # no dep
            TaskState(id="t3", task="c", dependencies=["a"], priority=3),
        ])
        mgr.transition("t1", ExecutionStatus.RUNNING)
        mgr.transition("t1", ExecutionStatus.FAILED)
        blocked = mgr.block_dependents("t1")
        assert "t3" in blocked
        assert "t2" not in blocked
        assert mgr.get_task("t2").status == ExecutionStatus.PENDING


class TestDependencyLayers:
    """Tests for parallel layer computation."""

    def test_no_deps_single_layer(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", priority=2),
        ])
        layers = mgr.get_dependency_layers()
        assert len(layers) == 1
        assert set(layers[0]) == {"t1", "t2"}

    def test_chain_produces_sequential_layers(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="a", priority=1),
            TaskState(id="t2", task="b", dependencies=["a"], priority=2),
            TaskState(id="t3", task="c", dependencies=["b"], priority=3),
        ])
        layers = mgr.get_dependency_layers()
        assert len(layers) == 3
        assert layers[0] == ["t1"]
        assert layers[1] == ["t2"]
        assert layers[2] == ["t3"]

    def test_diamond_produces_correct_layers(self):
        mgr = StateManager()
        mgr.register_tasks([
            TaskState(id="t1", task="root", priority=1),
            TaskState(id="t2", task="left", dependencies=["root"], priority=2),
            TaskState(id="t3", task="right", dependencies=["root"], priority=3),
            TaskState(
                id="t4", task="join",
                dependencies=["left", "right"], priority=4,
            ),
        ])
        layers = mgr.get_dependency_layers()
        assert layers[0] == ["t1"]
        assert set(layers[1]) == {"t2", "t3"}
        assert layers[2] == ["t4"]
