"""
Ciel — State Manager

Manages the execution lifecycle of all tasks in a plan.
Handles dependency resolution, cycle detection, state transitions,
and execution graph validation.

This is critical infrastructure. Every transition is audited.
"""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone

from state.task_state import (
    ExecutionStatus,
    StateTransition,
    TaskState,
    VALID_TRANSITIONS,
)
from utils.logger import get_logger

logger = get_logger("state.manager")


class InvalidDependencyGraph(Exception):
    """Raised when the task dependency graph is invalid."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Invalid dependency graph: {reason}")


class InvalidTransition(Exception):
    """Raised when an illegal state transition is attempted."""

    def __init__(self, task_id: str, from_s: str, to_s: str) -> None:
        super().__init__(
            f"Invalid transition for task '{task_id}': {from_s} → {to_s}"
        )


class StateManager:
    """
    Manages task states, dependency resolution, and execution ordering.

    Responsibilities:
    1. Register tasks and validate the dependency graph
    2. Enforce legal state transitions
    3. Record full audit trail of every transition
    4. Determine which tasks are ready to execute
    5. Block dependents when a task fails
    6. Provide execution ordering via topological sort
    """

    def __init__(self) -> None:
        self._tasks: dict[str, TaskState] = {}
        self._task_name_to_ids: dict[str, list[str]] = defaultdict(list)
        self._transitions: list[StateTransition] = []
        self._execution_order: list[str] = []

    # ── Registration ─────────────────────────────────────────

    def register_tasks(self, tasks: list[TaskState]) -> None:
        """
        Register all tasks and validate the dependency graph.

        Raises:
            InvalidDependencyGraph: On cycles, missing deps, or empty graph.
        """
        if not tasks:
            raise InvalidDependencyGraph("No tasks to register.")

        self._tasks.clear()
        self._task_name_to_ids.clear()

        for task in tasks:
            self._tasks[task.id] = task
            self._task_name_to_ids[task.task].append(task.id)

        self._validate_dependencies()
        self._detect_cycles()
        self._execution_order = self._topological_sort()

        logger.info(
            "tasks_registered",
            count=len(tasks),
            execution_order=self._execution_order,
        )

    # ── State Transitions ────────────────────────────────────

    def transition(
        self,
        task_id: str,
        new_status: ExecutionStatus,
        *,
        reason: str = "",
        error: str | None = None,
        result_data: dict | None = None,
    ) -> None:
        """
        Transition a task to a new status. Records audit trail.

        Raises:
            KeyError: If task_id is not registered.
            InvalidTransition: If the transition is illegal.
        """
        task = self._tasks[task_id]
        old_status = task.status

        if new_status not in VALID_TRANSITIONS.get(old_status, frozenset()):
            raise InvalidTransition(task_id, old_status, new_status)

        # Apply transition
        task.status = new_status

        if new_status == ExecutionStatus.RUNNING and task.started_at is None:
            task.started_at = datetime.now(timezone.utc)

        if new_status in (
            ExecutionStatus.SUCCESS,
            ExecutionStatus.FAILED,
            ExecutionStatus.TIMEOUT,
            ExecutionStatus.BLOCKED,
            ExecutionStatus.SKIPPED,
        ):
            task.completed_at = datetime.now(timezone.utc)

        if error is not None:
            task.error = error

        if result_data is not None:
            task.result_data = result_data

        # Record transition
        record = StateTransition(
            task_id=task_id,
            from_status=old_status,
            to_status=new_status,
            reason=reason,
        )
        self._transitions.append(record)

        logger.info(
            "state_transition",
            task_id=task_id,
            task=task.task,
            from_status=old_status,
            to_status=new_status,
            reason=reason,
        )

    # ── Dependency Queries ───────────────────────────────────

    def get_ready_tasks(self) -> list[TaskState]:
        """Return PENDING tasks whose dependencies are all SUCCESS."""
        ready = []
        for task in self._tasks.values():
            if task.status != ExecutionStatus.PENDING:
                continue
            if self._deps_satisfied(task):
                ready.append(task)
        return sorted(ready, key=lambda t: t.priority)

    def get_execution_order(self) -> list[str]:
        """Return task IDs in topological execution order."""
        return list(self._execution_order)

    def get_task(self, task_id: str) -> TaskState:
        """Return a task by ID."""
        return self._tasks[task_id]

    def get_all_tasks(self) -> list[TaskState]:
        """Return all tasks sorted by priority."""
        return sorted(self._tasks.values(), key=lambda t: t.priority)

    def get_transitions(self) -> list[StateTransition]:
        """Return the full audit trail."""
        return list(self._transitions)

    # ── Failure Handling ─────────────────────────────────────

    def block_dependents(self, failed_task_id: str) -> list[str]:
        """
        Transitively block all tasks that depend on the failed task.

        Returns list of blocked task IDs.
        """
        failed_task = self._tasks[failed_task_id]
        blocked_ids: list[str] = []

        # BFS through reverse dependency graph
        queue: deque[str] = deque()

        # Find direct dependents (tasks that list the failed task's name)
        for tid, task in self._tasks.items():
            if (
                failed_task.task in task.dependencies
                and task.status == ExecutionStatus.PENDING
            ):
                queue.append(tid)

        visited: set[str] = set()

        while queue:
            tid = queue.popleft()
            if tid in visited:
                continue
            visited.add(tid)

            task = self._tasks[tid]
            if task.status == ExecutionStatus.PENDING:
                self.transition(
                    tid,
                    ExecutionStatus.BLOCKED,
                    reason=f"Dependency '{failed_task.task}' failed.",
                )
                blocked_ids.append(tid)

                # Also block transitive dependents
                for other_id, other_task in self._tasks.items():
                    if (
                        task.task in other_task.dependencies
                        and other_task.status == ExecutionStatus.PENDING
                        and other_id not in visited
                    ):
                        queue.append(other_id)

        return blocked_ids

    def has_pending_tasks(self) -> bool:
        """Check if any tasks are still pending or running."""
        return any(
            t.status in (ExecutionStatus.PENDING, ExecutionStatus.RUNNING)
            for t in self._tasks.values()
        )

    # ── Graph Validation (Private) ───────────────────────────

    def _validate_dependencies(self) -> None:
        """Ensure all referenced dependencies map to registered tasks."""
        known_names = set(self._task_name_to_ids.keys())
        for task in self._tasks.values():
            for dep in task.dependencies:
                if dep not in known_names:
                    raise InvalidDependencyGraph(
                        f"Task '{task.task}' (id={task.id}) depends on "
                        f"'{dep}', which is not in the task graph. "
                        f"Known tasks: {sorted(known_names)}"
                    )

    def _detect_cycles(self) -> None:
        """DFS-based cycle detection on the dependency graph."""
        # Build adjacency list: task_name → [dependent_task_names]
        adjacency: dict[str, set[str]] = defaultdict(set)
        all_names: set[str] = set()

        for task in self._tasks.values():
            all_names.add(task.task)
            for dep_name in task.dependencies:
                adjacency[dep_name].add(task.task)

        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {name: WHITE for name in all_names}

        def dfs(node: str) -> bool:
            color[node] = GRAY
            for neighbor in adjacency.get(node, set()):
                if color[neighbor] == GRAY:
                    return True  # cycle found
                if color[neighbor] == WHITE and dfs(neighbor):
                    return True
            color[node] = BLACK
            return False

        for name in all_names:
            if color[name] == WHITE:
                if dfs(name):
                    raise InvalidDependencyGraph(
                        f"Cycle detected in dependency graph involving "
                        f"task '{name}'."
                    )

    def _topological_sort(self) -> list[str]:
        """
        Kahn's algorithm. Returns task IDs in dependency-safe order.
        Tasks at the same level are sorted by priority.
        """
        # Build in-degree map using task names
        in_degree: dict[str, int] = defaultdict(int)
        adjacency: dict[str, set[str]] = defaultdict(set)
        name_to_tasks: dict[str, list[TaskState]] = defaultdict(list)

        for task in self._tasks.values():
            name_to_tasks[task.task].append(task)
            if task.task not in in_degree:
                in_degree[task.task] = 0
            for dep in task.dependencies:
                adjacency[dep].add(task.task)
                in_degree[task.task] += 1

        # Start with tasks that have no dependencies
        queue: deque[str] = deque(
            sorted(
                [name for name, deg in in_degree.items() if deg == 0],
                key=lambda n: min(t.priority for t in name_to_tasks[n]),
            )
        )

        order: list[str] = []

        while queue:
            name = queue.popleft()
            # Add all task IDs for this name, sorted by priority
            for task in sorted(name_to_tasks[name], key=lambda t: t.priority):
                order.append(task.id)

            for neighbor in sorted(
                adjacency[name],
                key=lambda n: min(t.priority for t in name_to_tasks[n]),
            ):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        return order

    def _deps_satisfied(self, task: TaskState) -> bool:
        """
        Check if all dependencies for a task are SUCCESS.

        WARNING (Phase 3.1 documented limitation): Dependencies are resolved
        by task NAME, not task ID. If multiple tasks share the same name,
        ALL must be SUCCESS for a dependent to become ready. This is correct
        for current usage (no plan sets depends_on), but will need migration
        to ID-based resolution if dependency graphs are introduced.
        """
        for dep_name in task.dependencies:
            dep_ids = self._task_name_to_ids.get(dep_name, [])
            if not dep_ids:
                return False
            # All tasks with the dependency name must be SUCCESS
            if not all(
                self._tasks[did].status == ExecutionStatus.SUCCESS
                for did in dep_ids
            ):
                return False
        return True

    def get_dependency_layers(self) -> list[list[str]]:
        """
        Group task IDs into layers for parallel execution.

        Layer 0: tasks with no dependencies
        Layer 1: tasks depending only on layer 0
        etc.
        """
        if not self._execution_order:
            return []

        layers: list[list[str]] = []
        assigned: dict[str, int] = {}  # task_name → layer index

        # Process in topological order
        name_order: list[str] = []
        seen: set[str] = set()
        for tid in self._execution_order:
            name = self._tasks[tid].task
            if name not in seen:
                name_order.append(name)
                seen.add(name)

        for name in name_order:
            tasks_for_name = [
                t for t in self._tasks.values() if t.task == name
            ]
            if not tasks_for_name:
                continue

            deps = tasks_for_name[0].dependencies
            if not deps:
                layer = 0
            else:
                layer = max(assigned.get(d, 0) for d in deps) + 1

            assigned[name] = layer

            while len(layers) <= layer:
                layers.append([])

            for t in sorted(tasks_for_name, key=lambda x: x.priority):
                layers[layer].append(t.id)

        return layers
