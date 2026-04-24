"""
Ciel — Project Decomposer (Phase 9)

Breaks mission plans into milestones with execution ordering,
dependency resolution, and recovery checkpoints.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    AgentRole, Milestone, MissionPlan, ProjectDecomposition, RiskLevel,
)


class ProjectDecomposer:
    """Decomposes mission plans into ordered milestones.

    Every milestone declares agent roles, dependencies, and checkpoints.
    """

    @staticmethod
    def generate(plan: MissionPlan) -> ProjectDecomposition:
        """Generate a project decomposition from a mission plan."""
        milestones: list[Milestone] = []
        order: list[str] = []
        checkpoints: list[str] = []

        # Phase 1: Architecture (always first)
        milestones.append(Milestone(
            name="architecture_design",
            description=f"Design architecture for: {plan.objective}",
            agent_roles=(AgentRole.ARCHITECT, AgentRole.SECURITY),
            risk_level=RiskLevel.LOW,
        ))
        order.append("architecture_design")
        checkpoints.append("post_architecture")

        # Phase 2: Core modules
        for module in plan.modules:
            ms_name = f"implement_{module}"
            milestones.append(Milestone(
                name=ms_name,
                description=f"Implement module: {module}",
                agent_roles=(AgentRole.CODE, AgentRole.TEST),
                dependencies=("architecture_design",),
                risk_level=RiskLevel.MEDIUM,
            ))
            order.append(ms_name)

        checkpoints.append("post_implementation")

        # Phase 3: Testing
        milestones.append(Milestone(
            name="testing_validation",
            description="Run full test suite and edge case validation",
            agent_roles=(AgentRole.TEST, AgentRole.DEBUG),
            dependencies=tuple(f"implement_{m}" for m in plan.modules),
            risk_level=RiskLevel.MEDIUM,
        ))
        order.append("testing_validation")
        checkpoints.append("post_testing")

        # Phase 4: Review
        milestones.append(Milestone(
            name="code_review",
            description="Code review and standards validation",
            agent_roles=(AgentRole.REVIEW, AgentRole.SECURITY),
            dependencies=("testing_validation",),
            risk_level=RiskLevel.MEDIUM,
        ))
        order.append("code_review")
        checkpoints.append("post_review")

        # Phase 5: Security audit
        milestones.append(Milestone(
            name="security_audit",
            description="Security analysis and vulnerability detection",
            agent_roles=(AgentRole.SECURITY,),
            dependencies=("code_review",),
            risk_level=RiskLevel.HIGH,
        ))
        order.append("security_audit")
        checkpoints.append("post_security")

        # Phase 6: Deployment (if applicable)
        if any(m in str(plan.modules) for m in ("deployment", "api", "frontend")):
            milestones.append(Milestone(
                name="deployment",
                description="Local deployment and verification",
                agent_roles=(AgentRole.DEPLOYMENT, AgentRole.SECURITY),
                dependencies=("security_audit",),
                requires_checkpoint=True,
                risk_level=RiskLevel.HIGH,
            ))
            order.append("deployment")
            checkpoints.append("post_deployment")

        total_agents = len(set(
            role for ms in milestones for role in ms.agent_roles
        ))

        return ProjectDecomposition(
            mission_objective=plan.objective,
            milestones=tuple(milestones),
            execution_order=tuple(order),
            total_agents_required=total_agents,
            recovery_checkpoints=tuple(checkpoints),
            rationale=(
                f"Decomposed '{plan.objective}' into {len(milestones)} milestones. "
                f"Execution order: {' → '.join(order)}. "
                f"Recovery checkpoints: {len(checkpoints)}. "
                f"Total agent roles: {total_agents}."
            ),
        )
