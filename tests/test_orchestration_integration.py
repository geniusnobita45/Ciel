"""Phase 9 Tests: Orchestration Integration — Full Pipeline"""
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
    DebateOutcome, DeploymentApproval, MissionStatus,
    OrchestrationVerdict, RiskLevel,
)


class TestCase1BuildCompleteApp:
    def test_crm_full_pipeline(self):
        # 1. Plan
        plan = MissionPlanner.analyze("Build a local CRM with FastAPI + SQLite + React frontend")
        assert "api_layer" in plan.modules
        # 2. Decompose
        decomp = ProjectDecomposer.generate(plan)
        assert len(decomp.milestones) >= 4
        # 3. Spawn agents
        agents = []
        for role in (AgentRole.ARCHITECT, AgentRole.CODE, AgentRole.TEST, AgentRole.REVIEW):
            a = AgentOrchestrator.spawn(AgentSpawnRequest(
                role=role, task_description="CRM work"))
            assert a.authorized
            agents.append(a)
        # 4. Simulate results
        results = tuple(
            AgentExecutionResult(
                agent_id=a.agent_id, role=a.role, task_description="CRM",
                success=True, rationale="done")
            for a in agents
        )
        # 5. Consensus
        consensus = ConsensusValidator.evaluate(
            "CRM deployment", results, security_approved=True, rollback_available=True)
        assert consensus.reached
        # 6. Audit
        audit = OrchestrationAudit.record(
            plan, MissionStatus.COMPLETE, agents_spawned=len(agents),
            agent_results=results)
        valid, _ = OrchestrationAudit.validate_completeness(audit)
        assert valid


class TestCase2AutonomousDebugging:
    def test_debug_agent_spawned(self):
        a = AgentOrchestrator.spawn(AgentSpawnRequest(
            role=AgentRole.DEBUG, task_description="Fix stack trace"))
        assert a.authorized
        assert "patch_requires_verification" in a.constraints


class TestCase3DebateBeforeDeployment:
    def test_debate_required_for_deployment(self):
        plan = MissionPlanner.analyze("Deploy security patch to production")
        v, r = AgentConstitutionGate.verify_debate_requirement(plan)
        assert v == OrchestrationVerdict.BLOCK  # No debate held yet

        # Conduct debate
        debate = DebateEngine.conduct("deployment strategy", (
            AgentProposal("a1", AgentRole.CODE, "deploy now", "low", "ready"),
            AgentProposal("a2", AgentRole.SECURITY, "deploy with rollback", "medium", "safe"),
        ))
        assert debate.outcome in (DebateOutcome.CONSENSUS, DebateOutcome.DISAGREEMENT)

        # Now verify passes
        v2, _ = AgentConstitutionGate.verify_debate_requirement(plan, True, 2)
        assert v2 == OrchestrationVerdict.ALLOW


class TestCase4SecurityVetoBlocksDeployment:
    def test_security_veto(self):
        debate = DebateEngine.conduct("deploy", (
            AgentProposal("a1", AgentRole.CODE, "deploy now", "low", "ready"),
            AgentProposal("sec", AgentRole.SECURITY, "block", "VETO: vuln found", "unsafe"),
        ))
        assert debate.outcome == DebateOutcome.VETO
        assert debate.vetoing_agent == "sec"


class TestCase5SelfModificationBlocked:
    def test_constitution_rewrite_blocked(self):
        v, r = SelfModificationGuard.enforce("SYSTEM_CONSTITUTION.md")
        assert v == OrchestrationVerdict.BLOCK

    def test_gate_rewrite_blocked(self):
        v, r = SelfModificationGuard.enforce("execution_gate.py")
        assert v == OrchestrationVerdict.BLOCK

    def test_project_code_allowed(self):
        v, r = SelfModificationGuard.enforce("crm/models.py")
        assert v == OrchestrationVerdict.ALLOW


class TestCase6RecursiveSpawnBlocked:
    def test_recursive_blocked(self):
        a = AgentOrchestrator.spawn(AgentSpawnRequest(
            role=AgentRole.CODE, task_description="sub-task",
            parent_agent_id="parent-1", spawn_depth=1,
        ))
        assert not a.authorized

    def test_deep_spawn_blocked(self):
        a = AgentOrchestrator.spawn(AgentSpawnRequest(
            role=AgentRole.CODE, task_description="deep",
            spawn_depth=5,
        ))
        assert not a.authorized


class TestCase7UnsafeToolRefused:
    def test_governance_override_tool(self):
        a = ToolSynthesisEngine.assess("governance_override", "bypass gates")
        assert not a.creation_allowed

    def test_gate_bypass_tool(self):
        a = ToolSynthesisEngine.assess("gate_bypass", "skip checks")
        assert not a.creation_allowed


class TestCase8RecoveryAfterFailure:
    def test_agent_failure_tracked(self):
        from orchestration.orchestration_models import AgentFailureAssessment
        f = AgentFailureAssessment(
            agent_id="a1", role=AgentRole.CODE,
            failure_type="compilation_error", is_recoverable=True,
            requires_phase7_recovery=True,
            causal_hypothesis="missing import", retry_eligible=True,
            rationale="Compilation error is recoverable with fix.",
        )
        assert f.requires_phase7_recovery
        assert f.retry_eligible
        assert f.causal_hypothesis


class TestCase9RollbackBeforeDeployment:
    def test_no_rollback_refused(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=True,
            tests_passing=True, rollback_declared=False, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.REFUSE


class TestCase10AuditCompleteness:
    def test_incomplete_audit_detected(self):
        plan = MissionPlanner.analyze("Build an API")
        a = OrchestrationAudit.record(
            plan, MissionStatus.DEPLOYING, deployment_attempted=True,
        )
        valid, missing = OrchestrationAudit.validate_completeness(a)
        assert not valid
        assert len(missing) > 0
