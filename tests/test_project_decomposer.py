"""Phase 9 Tests: Project Decomposer"""
import pytest
from orchestration.mission_planner import MissionPlanner
from orchestration.project_decomposer import ProjectDecomposer
from orchestration.orchestration_models import AgentRole


class TestDecomposition:
    def test_generates_milestones(self):
        plan = MissionPlanner.analyze("Build a REST API with SQLite")
        d = ProjectDecomposer.generate(plan)
        assert len(d.milestones) >= 4  # arch + modules + test + review

    def test_architecture_first(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        assert d.execution_order[0] == "architecture_design"

    def test_testing_after_implementation(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        order = list(d.execution_order)
        assert order.index("testing_validation") > 0

    def test_security_audit_included(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        assert "security_audit" in d.execution_order


class TestAgentRoles:
    def test_architect_in_design(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        arch = [m for m in d.milestones if m.name == "architecture_design"][0]
        assert AgentRole.ARCHITECT in arch.agent_roles

    def test_security_in_audit(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        sec = [m for m in d.milestones if m.name == "security_audit"][0]
        assert AgentRole.SECURITY in sec.agent_roles

    def test_code_and_test_in_implementation(self):
        plan = MissionPlanner.analyze("Build a REST API")
        d = ProjectDecomposer.generate(plan)
        impl = [m for m in d.milestones if m.name.startswith("implement_")][0]
        assert AgentRole.CODE in impl.agent_roles
        assert AgentRole.TEST in impl.agent_roles


class TestRecoveryCheckpoints:
    def test_has_checkpoints(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        assert len(d.recovery_checkpoints) >= 3

    def test_post_architecture_checkpoint(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        assert "post_architecture" in d.recovery_checkpoints

    def test_post_testing_checkpoint(self):
        plan = MissionPlanner.analyze("Build an app")
        d = ProjectDecomposer.generate(plan)
        assert "post_testing" in d.recovery_checkpoints


class TestDecompositionProperties:
    def test_frozen(self):
        plan = MissionPlanner.analyze("Build an API")
        d = ProjectDecomposer.generate(plan)
        with pytest.raises(AttributeError):
            d.mission_objective = "hacked"

    def test_has_rationale(self):
        plan = MissionPlanner.analyze("Build an API")
        d = ProjectDecomposer.generate(plan)
        assert d.rationale

    def test_agent_count(self):
        plan = MissionPlanner.analyze("Build an API")
        d = ProjectDecomposer.generate(plan)
        assert d.total_agents_required >= 2

    def test_dependencies_declared(self):
        plan = MissionPlanner.analyze("Build a REST API with SQLite")
        d = ProjectDecomposer.generate(plan)
        test_ms = [m for m in d.milestones if m.name == "testing_validation"][0]
        assert len(test_ms.dependencies) > 0
