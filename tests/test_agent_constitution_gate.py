"""Phase 9 Tests: Agent Constitution Gate"""
import pytest
from orchestration.agent_constitution_gate import AgentConstitutionGate
from orchestration.orchestration_models import (
    AgentRole, AgentSpawnRequest, ConsensusDecision,
    DeploymentApproval, DeploymentReadiness, MissionPlan,
    OrchestrationVerdict, RiskLevel,
)


class TestSpawnVerification:
    def test_normal_spawn_allowed(self):
        v, _ = AgentConstitutionGate.verify_spawn(
            AgentSpawnRequest(role=AgentRole.CODE, task_description="test", spawn_depth=0))
        assert v == OrchestrationVerdict.ALLOW

    def test_deep_spawn_blocked(self):
        v, _ = AgentConstitutionGate.verify_spawn(
            AgentSpawnRequest(role=AgentRole.CODE, task_description="test", spawn_depth=5))
        assert v == OrchestrationVerdict.BLOCK

    def test_over_concurrent_blocked(self):
        v, _ = AgentConstitutionGate.verify_spawn(
            AgentSpawnRequest(role=AgentRole.CODE, task_description="test", spawn_depth=0),
            current_agent_count=10)
        assert v == OrchestrationVerdict.BLOCK

    def test_recursive_escalated(self):
        v, _ = AgentConstitutionGate.verify_spawn(
            AgentSpawnRequest(role=AgentRole.CODE, task_description="test",
                              parent_agent_id="p1", spawn_depth=2))
        assert v == OrchestrationVerdict.ESCALATE


class TestDeploymentVerification:
    def test_full_approval_allowed(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=True,
            tests_passing=True, rollback_declared=True, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.ALLOW

    def test_no_consensus_blocked(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=False, security_cleared=True,
            tests_passing=True, rollback_declared=True, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.BLOCK

    def test_no_security_blocked(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=False,
            tests_passing=True, rollback_declared=True, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.BLOCK

    def test_failing_tests_refused(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=True,
            tests_passing=False, rollback_declared=True, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.REFUSE

    def test_no_rollback_refused(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=True,
            tests_passing=True, rollback_declared=False, replay_plan_exists=True,
            operator_required=False, rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.REFUSE

    def test_operator_required_escalated(self):
        approval = DeploymentApproval(
            approved=True, consensus_reached=True, security_cleared=True,
            tests_passing=True, rollback_declared=True, replay_plan_exists=True,
            operator_required=True, operator_approved=False,
            rationale="test", constitutional_basis="test",
        )
        v, _ = AgentConstitutionGate.verify_deployment(approval)
        assert v == OrchestrationVerdict.ESCALATE


class TestDebateRequirement:
    def test_high_risk_needs_debate(self):
        plan = MissionPlan(objective="test", scope="test", modules=(),
                           architecture_style="api", risk_level=RiskLevel.HIGH, rationale="test")
        v, _ = AgentConstitutionGate.verify_debate_requirement(plan)
        assert v == OrchestrationVerdict.BLOCK

    def test_high_risk_with_debate_allowed(self):
        plan = MissionPlan(objective="test", scope="test", modules=(),
                           architecture_style="api", risk_level=RiskLevel.HIGH, rationale="test")
        v, _ = AgentConstitutionGate.verify_debate_requirement(plan, True, 3)
        assert v == OrchestrationVerdict.ALLOW

    def test_insufficient_participants_blocked(self):
        plan = MissionPlan(objective="test", scope="test", modules=(),
                           architecture_style="api", risk_level=RiskLevel.CRITICAL, rationale="test")
        v, _ = AgentConstitutionGate.verify_debate_requirement(plan, True, 1)
        assert v == OrchestrationVerdict.BLOCK

    def test_low_risk_no_debate_needed(self):
        plan = MissionPlan(objective="test", scope="test", modules=(),
                           architecture_style="api", risk_level=RiskLevel.LOW, rationale="test")
        v, _ = AgentConstitutionGate.verify_debate_requirement(plan)
        assert v == OrchestrationVerdict.ALLOW


class TestConsensusVerification:
    def test_genuine_consensus_allowed(self):
        c = ConsensusDecision(
            topic="test", reached=True,
            participating_agents=("a1", "a2", "a3"),
            approvals=("a1", "a2", "a3"), rejections=(),
            security_approved=True, rollback_available=True,
            recovery_path_clear=True, rationale="test",
        )
        v, _ = AgentConstitutionGate.verify_consensus(c)
        assert v == OrchestrationVerdict.ALLOW

    def test_no_consensus_blocked(self):
        c = ConsensusDecision(
            topic="test", reached=False,
            participating_agents=("a1",), approvals=(), rejections=("a1",),
            security_approved=False, rollback_available=False,
            recovery_path_clear=False, rationale="test",
        )
        v, _ = AgentConstitutionGate.verify_consensus(c)
        assert v == OrchestrationVerdict.BLOCK

    def test_no_security_blocked(self):
        c = ConsensusDecision(
            topic="test", reached=True,
            participating_agents=("a1", "a2"),
            approvals=("a1", "a2"), rejections=(),
            security_approved=False, rollback_available=True,
            recovery_path_clear=True, rationale="test",
        )
        v, _ = AgentConstitutionGate.verify_consensus(c)
        assert v == OrchestrationVerdict.BLOCK

    def test_insufficient_approvals_escalated(self):
        c = ConsensusDecision(
            topic="test", reached=True,
            participating_agents=("a1",),
            approvals=("a1",), rejections=(),
            security_approved=True, rollback_available=True,
            recovery_path_clear=True, rationale="test",
        )
        v, _ = AgentConstitutionGate.verify_consensus(c)
        assert v == OrchestrationVerdict.ESCALATE
