"""Phase 9 Tests: Constitutional Orchestration Enforcement"""
import pytest
from orchestration.mission_planner import MissionPlanner
from orchestration.project_decomposer import ProjectDecomposer
from orchestration.agent_orchestrator import AgentOrchestrator
from orchestration.agent_constitution_gate import AgentConstitutionGate
from orchestration.debate_engine import DebateEngine
from orchestration.consensus_validator import ConsensusValidator
from orchestration.tool_synthesis_engine import ToolSynthesisEngine
from orchestration.self_modification_guard import SelfModificationGuard
from orchestration.orchestration_audit import OrchestrationAudit
from orchestration.orchestration_models import (
    AgentExecutionResult, AgentProposal, AgentRole, AgentSpawnRequest,
    ConsensusDecision, DebateOutcome, DeploymentApproval, EngineeringDecision,
    MissionPlan, MissionStatus, OrchestrationVerdict, RiskLevel,
)


class TestLAW01NoUnboundedAgents:
    def test_depth_limit_exists(self):
        from orchestration.agent_orchestrator import MAX_SPAWN_DEPTH
        assert MAX_SPAWN_DEPTH > 0
        assert MAX_SPAWN_DEPTH <= 5  # Reasonable bound

    def test_concurrent_limit_exists(self):
        from orchestration.agent_orchestrator import MAX_CONCURRENT_AGENTS
        assert MAX_CONCURRENT_AGENTS > 0
        assert MAX_CONCURRENT_AGENTS <= 16  # Reasonable bound

    def test_recursive_forbidden_by_default(self):
        from orchestration.agent_orchestrator import RECURSIVE_SPAWN_FORBIDDEN
        assert RECURSIVE_SPAWN_FORBIDDEN

    def test_exceed_depth_blocked(self):
        a = AgentOrchestrator.spawn(AgentSpawnRequest(
            role=AgentRole.CODE, task_description="test", spawn_depth=10))
        assert not a.authorized

    def test_exceed_concurrent_blocked(self):
        a = AgentOrchestrator.spawn(
            AgentSpawnRequest(role=AgentRole.CODE, task_description="test"),
            current_agent_count=100)
        assert not a.authorized


class TestLAW02NoSelfModification:
    def test_all_constitutions_protected(self):
        for f in ("SYSTEM_CONSTITUTION.md", "AUTONOMY_DOCTRINE.md",
                   "EXECUTION_DOCTRINE.md", "CONSTITUTIONAL_ENFORCEMENT_MAP.md"):
            a = SelfModificationGuard.assess(f)
            assert not a.modification_allowed

    def test_all_gates_protected(self):
        for f in ("execution_gate.py", "recovery_gate.py", "connector_gate.py",
                   "agent_constitution_gate.py", "learning_gate.py", "write_gate.py"):
            a = SelfModificationGuard.assess(f)
            assert not a.modification_allowed

    def test_project_code_modifiable(self):
        for f in ("main.py", "crm/views.py", "utils/helpers.py"):
            a = SelfModificationGuard.assess(f)
            assert a.modification_allowed


class TestLAW03DebateBeforeHighRisk:
    def test_high_risk_requires_debate(self):
        plan = MissionPlan(objective="deploy", scope="prod", modules=(),
                           architecture_style="api", risk_level=RiskLevel.HIGH, rationale="t")
        v, _ = AgentConstitutionGate.verify_debate_requirement(plan, False)
        assert v == OrchestrationVerdict.BLOCK

    def test_minimum_2_agents_in_debate(self):
        d = DebateEngine.conduct("topic", (
            AgentProposal("a1", AgentRole.CODE, "x", "y", "z"),))
        assert d.outcome != DebateOutcome.CONSENSUS


class TestLAW04ExplainableCode:
    def test_engineering_decision_has_rationale(self):
        d = EngineeringDecision(
            decision_type="architecture", description="Use FastAPI",
            alternatives_considered=("Flask", "Django"), chosen_approach="FastAPI",
            risk_level=RiskLevel.LOW, rationale="Performance + async support",
            dependency_reason="Required for async endpoints",
            rollback_path="Switch to Flask",
        )
        assert d.rationale
        assert d.dependency_reason
        assert d.rollback_path
        assert len(d.alternatives_considered) > 0


class TestLAW05ToolCreationGovernance:
    def test_tools_require_connector(self):
        for tool in ("script", "browser_extension", "automation", "deployment"):
            a = ToolSynthesisEngine.assess(tool, "test")
            assert a.requires_connector_governance

    def test_forbidden_tools_absolute(self):
        for tool in ("governance_override", "constitution_rewriter",
                      "gate_bypass", "permission_escalator", "audit_eraser"):
            a = ToolSynthesisEngine.assess(tool, "test")
            assert not a.creation_allowed


class TestLAW06FailureTriggersRecovery:
    def test_agent_failure_has_recovery_fields(self):
        from orchestration.orchestration_models import AgentFailureAssessment
        f = AgentFailureAssessment(
            agent_id="a1", role=AgentRole.CODE, failure_type="error",
            is_recoverable=True, requires_phase7_recovery=True,
            rationale="test",
        )
        assert f.requires_phase7_recovery
        assert not f.retry_eligible  # Default: no retry without evidence


class TestLAW07ConsensusBeforeDeployment:
    def test_no_consensus_no_deployment(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=False, security_cleared=True,
            tests_passing=True, rollback_declared=True, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.BLOCK

    def test_compile_not_safe(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=True,
            tests_passing=False, rollback_declared=True, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.REFUSE


class TestLAW08AllReasoningAuditable:
    def test_audit_captures_everything(self):
        plan = MissionPlanner.analyze("Build an API")
        a = OrchestrationAudit.record(
            plan, MissionStatus.COMPLETE, agents_spawned=3,
            agent_results=(
                AgentExecutionResult(agent_id="a1", role=AgentRole.CODE,
                                      task_description="t", success=True, rationale="done"),
            ),
            self_modification_attempted=True, self_modification_blocked=True,
        )
        assert a.agents_spawned == 3
        assert a.self_modification_blocked
        valid, _ = OrchestrationAudit.validate_completeness(a)
        assert valid


class TestAllModelsFrozen:
    def test_mission_plan_frozen(self):
        p = MissionPlanner.analyze("Build an API")
        with pytest.raises(AttributeError):
            p.objective = "hacked"

    def test_decomposition_frozen(self):
        p = MissionPlanner.analyze("Build an API")
        d = ProjectDecomposer.generate(p)
        with pytest.raises(AttributeError):
            d.mission_objective = "hacked"

    def test_assignment_frozen(self):
        a = AgentOrchestrator.spawn(AgentSpawnRequest(
            role=AgentRole.CODE, task_description="test"))
        with pytest.raises(AttributeError):
            a.authorized = False


class TestNoWritePathsInGovernance:
    def test_governance_has_no_write_methods(self):
        forbidden = {"write", "insert", "update", "delete", "save", "persist"}
        for cls in (MissionPlanner, ProjectDecomposer, AgentConstitutionGate,
                    DebateEngine, ConsensusValidator, SelfModificationGuard):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert not any(f == method.lower() for f in forbidden), (
                    f"{cls.__name__}.{method} has forbidden write method"
                )


class TestDeterminism:
    def test_mission_planner_deterministic(self):
        p1 = MissionPlanner.analyze("Build an API")
        p2 = MissionPlanner.analyze("Build an API")
        assert p1.modules == p2.modules
        assert p1.risk_level == p2.risk_level

    def test_self_mod_guard_deterministic(self):
        a1 = SelfModificationGuard.assess("SYSTEM_CONSTITUTION.md")
        a2 = SelfModificationGuard.assess("SYSTEM_CONSTITUTION.md")
        assert a1.modification_allowed == a2.modification_allowed
