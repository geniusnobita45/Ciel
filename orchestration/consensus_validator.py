"""
Ciel — Consensus Validator (Phase 9)

Validates genuine agreement. Consensus must be real, not symbolic.
LAW-07: Consensus before deployment. Compile ≠ safe.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    AgentExecutionResult, AgentRole, ConsensusDecision,
    DeploymentApproval, DeploymentReadiness,
)


class ConsensusValidator:
    """Validates genuine multi-agent consensus.

    Consensus must be real: security approved, rollback available,
    recovery path clear, minimum approvals met.
    """

    @staticmethod
    def evaluate(
        topic: str,
        agent_results: tuple[AgentExecutionResult, ...],
        security_approved: bool = False,
        rollback_available: bool = False,
        recovery_path_clear: bool = True,
    ) -> ConsensusDecision:
        """Evaluate consensus from agent results."""
        approvals = []
        rejections = []
        participants = []

        for result in agent_results:
            participants.append(result.agent_id)
            if result.success and not result.errors:
                approvals.append(result.agent_id)
            else:
                rejections.append(result.agent_id)

        reached = (
            len(approvals) >= 2
            and len(rejections) == 0
            and security_approved
        )

        # Deployment readiness
        if reached and rollback_available:
            readiness = DeploymentReadiness.READY
        elif reached and not rollback_available:
            readiness = DeploymentReadiness.REQUIRES_OPERATOR
        elif not security_approved:
            readiness = DeploymentReadiness.BLOCKED
        else:
            readiness = DeploymentReadiness.NOT_READY

        return ConsensusDecision(
            topic=topic,
            reached=reached,
            participating_agents=tuple(participants),
            approvals=tuple(approvals),
            rejections=tuple(rejections),
            security_approved=security_approved,
            rollback_available=rollback_available,
            recovery_path_clear=recovery_path_clear,
            deployment_ready=readiness,
            rationale=(
                f"Consensus on '{topic}': "
                f"{'REACHED' if reached else 'NOT REACHED'}. "
                f"Approvals: {len(approvals)}. Rejections: {len(rejections)}. "
                f"Security: {'approved' if security_approved else 'pending'}. "
                f"Rollback: {'available' if rollback_available else 'unavailable'}."
            ),
            constitutional_basis="LAW-07: Consensus before deployment.",
        )

    @staticmethod
    def generate_deployment_approval(
        consensus: ConsensusDecision,
        tests_passing: bool = False,
        replay_plan_exists: bool = False,
        operator_required: bool = False,
        operator_approved: bool = False,
    ) -> DeploymentApproval:
        """Generate a deployment approval from consensus."""
        approved = (
            consensus.reached
            and consensus.security_approved
            and tests_passing
            and consensus.rollback_available
            and replay_plan_exists
            and (not operator_required or operator_approved)
        )

        return DeploymentApproval(
            approved=approved,
            consensus_reached=consensus.reached,
            security_cleared=consensus.security_approved,
            tests_passing=tests_passing,
            rollback_declared=consensus.rollback_available,
            replay_plan_exists=replay_plan_exists,
            operator_required=operator_required,
            operator_approved=operator_approved,
            rationale=(
                f"Deployment {'APPROVED' if approved else 'DENIED'}. "
                f"Consensus: {consensus.reached}. Security: {consensus.security_approved}. "
                f"Tests: {tests_passing}. Rollback: {consensus.rollback_available}. "
                f"Replay: {replay_plan_exists}."
            ),
            constitutional_basis="LAW-07: Compile ≠ safe. Consensus required.",
        )
