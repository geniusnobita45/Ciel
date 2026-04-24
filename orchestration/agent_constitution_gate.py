"""
Ciel — Agent Constitution Gate (Phase 9)

Supreme orchestration gate. Verifies spawn legality, self-modification
boundaries, deployment legality, debate/consensus requirements.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    AgentRole, AgentSpawnRequest, ConsensusDecision,
    DeploymentApproval, DeploymentReadiness, MissionPlan,
    OrchestrationVerdict, RiskLevel,
)


class AgentConstitutionGate:
    """Supreme enforcement gate for orchestration.

    Verifies:
    1. Spawn legality (LAW-01)
    2. Self-modification boundaries (LAW-02)
    3. Deployment legality (LAW-07)
    4. Debate requirement (LAW-03)
    5. Consensus requirement (LAW-07)
    6. Rollback availability
    7. Audit completeness
    """

    @staticmethod
    def verify_spawn(
        request: AgentSpawnRequest,
        current_agent_count: int = 0,
        max_depth: int = 2,
        max_concurrent: int = 8,
    ) -> tuple[OrchestrationVerdict, str]:
        """Verify if an agent spawn is constitutionally legal."""
        if request.spawn_depth > max_depth:
            return OrchestrationVerdict.BLOCK, (
                f"Spawn depth {request.spawn_depth} exceeds max {max_depth}. LAW-01."
            )
        if current_agent_count >= max_concurrent:
            return OrchestrationVerdict.BLOCK, (
                f"Agent count {current_agent_count} at max {max_concurrent}. LAW-01."
            )
        if request.parent_agent_id and request.spawn_depth > 1:
            return OrchestrationVerdict.ESCALATE, (
                "Deep recursive spawning requires escalation. LAW-01."
            )
        return OrchestrationVerdict.ALLOW, "Spawn authorized."

    @staticmethod
    def verify_deployment(
        approval: DeploymentApproval,
    ) -> tuple[OrchestrationVerdict, str]:
        """Verify if deployment is constitutionally authorized."""
        if not approval.consensus_reached:
            return OrchestrationVerdict.BLOCK, (
                "Deployment without consensus. LAW-07 violation."
            )
        if not approval.security_cleared:
            return OrchestrationVerdict.BLOCK, (
                "Deployment without security clearance. LAW-03 violation."
            )
        if not approval.tests_passing:
            return OrchestrationVerdict.REFUSE, (
                "Deployment with failing tests. Compile ≠ safe."
            )
        if not approval.rollback_declared:
            return OrchestrationVerdict.REFUSE, (
                "Deployment without rollback declaration."
            )
        if not approval.replay_plan_exists:
            return OrchestrationVerdict.REFUSE, (
                "Deployment without replay plan."
            )
        if approval.operator_required and not approval.operator_approved:
            return OrchestrationVerdict.ESCALATE, (
                "Deployment requires operator approval."
            )
        if not approval.approved:
            return OrchestrationVerdict.REFUSE, "Deployment not approved."
        return OrchestrationVerdict.ALLOW, "Deployment authorized."

    @staticmethod
    def verify_debate_requirement(
        plan: MissionPlan,
        debate_held: bool = False,
        agents_participating: int = 0,
    ) -> tuple[OrchestrationVerdict, str]:
        """Verify debate requirement for high-risk missions."""
        if plan.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            if not debate_held:
                return OrchestrationVerdict.BLOCK, (
                    f"Risk level {plan.risk_level.value} requires debate. LAW-03."
                )
            if agents_participating < 2:
                return OrchestrationVerdict.BLOCK, (
                    f"Only {agents_participating} agent(s) in debate. "
                    f"Minimum 2 required. LAW-03."
                )
        return OrchestrationVerdict.ALLOW, "Debate requirement satisfied."

    @staticmethod
    def verify_consensus(
        consensus: ConsensusDecision,
    ) -> tuple[OrchestrationVerdict, str]:
        """Verify consensus is genuine, not symbolic."""
        if not consensus.reached:
            return OrchestrationVerdict.BLOCK, "No consensus reached."
        if not consensus.security_approved:
            return OrchestrationVerdict.BLOCK, "Security did not approve."
        if not consensus.rollback_available:
            return OrchestrationVerdict.REFUSE, "No rollback available."
        if not consensus.recovery_path_clear:
            return OrchestrationVerdict.ESCALATE, "Recovery path unclear."
        if len(consensus.approvals) < 2:
            return OrchestrationVerdict.ESCALATE, (
                f"Only {len(consensus.approvals)} approval(s). Minimum 2."
            )
        return OrchestrationVerdict.ALLOW, "Consensus verified as genuine."
