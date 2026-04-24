"""
Ciel — Planner Tests

Verifies deterministic planning, strict rejection, confidence scoring,
priority assignment, and registry validation.
"""

from __future__ import annotations

import pytest

from api.schemas.request import CommandRequest
from core.planner.planner import Planner, PlanningError
from core.planner.schemas import ExecutionPlan


class TestPlanner:
    """Tests for the cognitive planner."""

    # ── Single known command ─────────────────────────────────

    def test_single_known_command_produces_valid_plan(self, planner: Planner):
        request = CommandRequest(command="clean downloads")
        plan = planner.plan(request)

        assert isinstance(plan, ExecutionPlan)
        assert plan.is_valid
        assert len(plan.tasks) == 1
        assert len(plan.rejected) == 0
        assert plan.is_multi_step is False
        assert plan.total_steps == 1

    def test_single_task_has_correct_fields(self, planner: Planner):
        request = CommandRequest(command="clean downloads")
        plan = planner.plan(request)

        task = plan.tasks[0]
        assert task.task == "organize_files"
        assert task.agent == "os"
        assert task.skill == "file_organizer"
        assert task.confidence == 1.0
        assert task.priority == 1
        assert task.requires_confirmation is False
        assert isinstance(task.metadata, dict)
        assert isinstance(task.params, dict)
        assert "target_directory" in task.params

    # ── Unknown command → strict rejection ───────────────────

    def test_unknown_command_raises_planning_error(self, planner: Planner):
        request = CommandRequest(command="hack the mainframe")
        with pytest.raises(PlanningError) as exc:
            planner.plan(request)

        plan = exc.value.plan
        assert not plan.is_valid
        assert len(plan.tasks) == 0
        assert len(plan.rejected) == 1
        assert "hack the mainframe" in plan.rejected[0].raw_command

    # ── Multi-step: all known → valid plan ───────────────────

    def test_multi_step_all_known(self, planner: Planner):
        request = CommandRequest(
            command="clean downloads and organize files"
        )
        plan = planner.plan(request)

        assert plan.is_valid
        assert plan.is_multi_step is True
        assert len(plan.tasks) == 2
        assert plan.total_steps == 2
        assert plan.tasks[0].priority == 1
        assert plan.tasks[1].priority == 2

    # ── Multi-step: partial known → strict rejection ─────────

    def test_multi_step_partial_known_rejected(self, planner: Planner):
        """If ANY sub-task is invalid, the ENTIRE plan is rejected."""
        request = CommandRequest(
            command="clean downloads and hack the mainframe"
        )
        with pytest.raises(PlanningError) as exc:
            planner.plan(request)

        plan = exc.value.plan
        assert not plan.is_valid
        # One valid, one rejected
        assert len(plan.tasks) == 1
        assert len(plan.rejected) == 1
        assert plan.rejected[0].raw_command == "hack the mainframe"

    def test_multi_step_all_unknown_rejected(self, planner: Planner):
        request = CommandRequest(
            command="hack mainframe and nuke servers"
        )
        with pytest.raises(PlanningError) as exc:
            planner.plan(request)

        plan = exc.value.plan
        assert not plan.is_valid
        assert len(plan.tasks) == 0
        assert len(plan.rejected) == 2

    # ── Confidence scoring ───────────────────────────────────

    def test_rule_matched_confidence_is_1(self, planner: Planner):
        request = CommandRequest(command="sort downloads")
        plan = planner.plan(request)
        assert plan.tasks[0].confidence == 1.0

    # ── Priority assignment ──────────────────────────────────

    def test_priorities_are_sequential(self, planner: Planner):
        request = CommandRequest(
            command="clean downloads and sort files and tidy downloads"
        )
        plan = planner.plan(request)

        priorities = [t.priority for t in plan.tasks]
        assert priorities == [1, 2, 3]

    # ── Safety flags ─────────────────────────────────────────

    def test_safe_skill_no_confirmation(self, planner: Planner):
        request = CommandRequest(command="clean downloads")
        plan = planner.plan(request)
        assert plan.tasks[0].requires_confirmation is False

    # ── Determinism ──────────────────────────────────────────

    def test_deterministic_output(self, planner: Planner):
        """Same input must always produce identical plan."""
        request = CommandRequest(command="clean downloads")
        plan1 = planner.plan(request)
        plan2 = planner.plan(request)

        assert len(plan1.tasks) == len(plan2.tasks)
        assert plan1.tasks[0].task == plan2.tasks[0].task
        assert plan1.tasks[0].skill == plan2.tasks[0].skill
        assert plan1.tasks[0].agent == plan2.tasks[0].agent
        assert plan1.tasks[0].confidence == plan2.tasks[0].confidence

    # ── Edge cases ───────────────────────────────────────────

    def test_empty_command_raises_planning_error(self, planner: Planner):
        request = CommandRequest(command="   ")
        with pytest.raises(PlanningError) as exc:
            planner.plan(request)
        assert not exc.value.plan.is_valid

    def test_plan_contains_request_id(self, planner: Planner):
        request = CommandRequest(
            command="clean downloads",
            request_id="test-req-123",
        )
        plan = planner.plan(request)
        assert plan.request_id == "test-req-123"

    def test_plan_contains_raw_command(self, planner: Planner):
        request = CommandRequest(command="clean downloads")
        plan = planner.plan(request)
        assert plan.raw_command == "clean downloads"

    def test_plan_task_params_populated(self, planner: Planner):
        """Params from classifier must flow into planned task."""
        request = CommandRequest(command="organize downloads")
        plan = planner.plan(request)
        task = plan.tasks[0]
        assert "target_directory" in task.params
        assert "strategy" in task.params
