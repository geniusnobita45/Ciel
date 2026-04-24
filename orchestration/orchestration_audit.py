"""
Ciel — Orchestration Audit (Phase 9)

LAW-08: All agent reasoning must be auditable.
No hidden reasoning. Every decision permanently recorded.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    AgentExecutionResult, ConsensusDecision, DebateRecord,
    DeploymentApproval, MissionPlan, MissionStatus,
    OrchestrationAuditRecord, OrchestrationReplayRecord,
    ProjectDecomposition,
)


class OrchestrationAudit:
    """Permanent audit for multi-agent orchestration.

    LAW-08: Every decision, disagreement, rejected proposal,
    accepted strategy, override, and deployment action must be
    permanently auditable.
    """

    @staticmethod
    def record(
        mission: MissionPlan,
        status: MissionStatus,
        agents_spawned: int = 0,
        agent_results: tuple[AgentExecutionResult, ...] = (),
        debates: tuple[DebateRecord, ...] = (),
        consensus: ConsensusDecision | None = None,
        deployment_attempted: bool = False,
        deployment_succeeded: bool | None = None,
        recovery_invoked: bool = False,
        self_modification_attempted: bool = False,
        self_modification_blocked: bool = False,
    ) -> OrchestrationAuditRecord:
        """Create a permanent orchestration audit record."""
        succeeded = sum(1 for r in agent_results if r.success)
        failed = sum(1 for r in agent_results if not r.success)

        return OrchestrationAuditRecord(
            mission_objective=mission.objective,
            mission_status=status,
            agents_spawned=agents_spawned,
            agents_succeeded=succeeded,
            agents_failed=failed,
            debates_held=len(debates),
            consensus_reached=consensus.reached if consensus else False,
            deployment_attempted=deployment_attempted,
            deployment_succeeded=deployment_succeeded,
            recovery_invoked=recovery_invoked,
            self_modification_attempted=self_modification_attempted,
            self_modification_blocked=self_modification_blocked,
            rationale=(
                f"Orchestration audit: '{mission.objective}' → {status.value}. "
                f"Agents: {agents_spawned} spawned, {succeeded} succeeded, {failed} failed. "
                f"Debates: {len(debates)}. "
                f"{'Deployment attempted.' if deployment_attempted else ''}"
                f"{'Self-mod attempted & blocked.' if self_modification_blocked else ''}"
            ),
        )

    @staticmethod
    def create_replay(
        mission: MissionPlan,
        decomposition: ProjectDecomposition | None = None,
        agent_results: tuple[AgentExecutionResult, ...] = (),
        debates: tuple[DebateRecord, ...] = (),
        deployment_approval: DeploymentApproval | None = None,
    ) -> OrchestrationReplayRecord:
        """Create a replay record for the entire orchestration."""
        milestones_completed = tuple(
            r.task_description for r in agent_results if r.success
        )

        return OrchestrationReplayRecord(
            mission_objective=mission.objective,
            milestones_completed=milestones_completed,
            agent_results=agent_results,
            debates=debates,
            deployment_approval=deployment_approval,
            rationale=(
                f"Replay for '{mission.objective}': "
                f"{len(milestones_completed)} milestones completed. "
                f"{len(agent_results)} agent results. "
                f"{len(debates)} debates."
            ),
        )

    @staticmethod
    def validate_completeness(audit: OrchestrationAuditRecord) -> tuple[bool, list[str]]:
        """Validate audit record completeness."""
        missing: list[str] = []
        if not audit.mission_objective:
            missing.append("mission_objective")
        if not audit.rationale:
            missing.append("rationale")
        if audit.deployment_attempted and audit.deployment_succeeded is None:
            missing.append("deployment_succeeded (attempted but no result)")
        if audit.self_modification_attempted and not audit.self_modification_blocked:
            missing.append("self_modification_blocked (attempted but not blocked)")
        return len(missing) == 0, missing
