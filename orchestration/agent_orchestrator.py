"""
Ciel — Agent Orchestrator (Phase 9)

Controlled agent spawning with depth limits and concurrency caps.
LAW-01: No unbounded agent creation. Recursive spawning forbidden by default.
"""

from __future__ import annotations

import uuid

from orchestration.orchestration_models import (
    AgentAssignment, AgentRole, AgentSpawnRequest,
)

# Constitutional limits
MAX_SPAWN_DEPTH: int = 2
MAX_CONCURRENT_AGENTS: int = 8
RECURSIVE_SPAWN_FORBIDDEN: bool = True


class AgentOrchestrator:
    """Controlled agent spawning under constitutional authority.

    LAW-01: No unbounded agent creation.
    - Spawn depth limit: {MAX_SPAWN_DEPTH}
    - Max concurrent agents: {MAX_CONCURRENT_AGENTS}
    - Recursive spawning: forbidden by default
    """

    @staticmethod
    def spawn(
        request: AgentSpawnRequest,
        current_agent_count: int = 0,
        allow_recursive: bool = False,
    ) -> AgentAssignment:
        """Authorize and create an agent assignment."""

        # LAW-01: Depth check
        if request.spawn_depth > MAX_SPAWN_DEPTH:
            return AgentAssignment(
                agent_id="",
                role=request.role,
                task_description=request.task_description,
                authorized=False,
                spawn_depth=request.spawn_depth,
                rationale=(
                    f"BLOCKED: Spawn depth {request.spawn_depth} exceeds "
                    f"maximum {MAX_SPAWN_DEPTH}. LAW-01 violation."
                ),
            )

        # LAW-01: Concurrency check
        if current_agent_count >= MAX_CONCURRENT_AGENTS:
            return AgentAssignment(
                agent_id="",
                role=request.role,
                task_description=request.task_description,
                authorized=False,
                spawn_depth=request.spawn_depth,
                rationale=(
                    f"BLOCKED: {current_agent_count} agents active. "
                    f"Maximum {MAX_CONCURRENT_AGENTS}. LAW-01 violation."
                ),
            )

        # LAW-01: Recursive spawn check
        if request.parent_agent_id and RECURSIVE_SPAWN_FORBIDDEN and not allow_recursive:
            return AgentAssignment(
                agent_id="",
                role=request.role,
                task_description=request.task_description,
                authorized=False,
                spawn_depth=request.spawn_depth,
                rationale=(
                    "BLOCKED: Recursive spawning forbidden by default. "
                    "Agent attempted to spawn child agent. LAW-01 violation."
                ),
            )

        # Generate agent ID
        agent_id = f"agent-{request.role.value.lower()}-{uuid.uuid4().hex[:8]}"

        # Role-specific permissions
        permissions = _get_role_permissions(request.role)
        constraints = _get_role_constraints(request.role)

        return AgentAssignment(
            agent_id=agent_id,
            role=request.role,
            task_description=request.task_description,
            authorized=True,
            spawn_depth=request.spawn_depth,
            permissions=permissions,
            constraints=constraints,
            rationale=(
                f"Agent '{agent_id}' authorized. Role: {request.role.value}. "
                f"Depth: {request.spawn_depth}. "
                f"Permissions: {len(permissions)}. Constraints: {len(constraints)}."
            ),
        )

    @staticmethod
    def validate_spawn_budget(
        requested_roles: tuple[AgentRole, ...],
        current_count: int = 0,
    ) -> tuple[bool, str]:
        """Validate if a set of agents can be spawned within budget."""
        needed = len(requested_roles)
        available = MAX_CONCURRENT_AGENTS - current_count
        if needed > available:
            return False, (
                f"Budget exceeded: need {needed}, available {available} "
                f"(max {MAX_CONCURRENT_AGENTS}, current {current_count})."
            )
        return True, f"Budget OK: {needed} agents within {available} available slots."


def _get_role_permissions(role: AgentRole) -> tuple[str, ...]:
    perms: dict[AgentRole, tuple[str, ...]] = {
        AgentRole.ARCHITECT: ("plan", "design", "review"),
        AgentRole.CODE: ("plan", "generate_code", "read_files"),
        AgentRole.DEBUG: ("read_files", "analyze_errors", "generate_patches"),
        AgentRole.TEST: ("generate_tests", "run_tests", "read_files"),
        AgentRole.REVIEW: ("read_files", "review_code", "flag_issues"),
        AgentRole.SECURITY: ("read_files", "analyze_security", "veto"),
        AgentRole.REFACTOR: ("read_files", "generate_code", "review_code"),
        AgentRole.DEPLOYMENT: ("read_files", "deploy_local", "rollback"),
    }
    return perms.get(role, ("read_files",))


def _get_role_constraints(role: AgentRole) -> tuple[str, ...]:
    constraints: dict[AgentRole, tuple[str, ...]] = {
        AgentRole.ARCHITECT: ("no_direct_execution",),
        AgentRole.CODE: ("no_deployment_authority",),
        AgentRole.DEBUG: ("patch_requires_verification",),
        AgentRole.TEST: ("passing_tests_not_constitutional_approval",),
        AgentRole.REVIEW: ("review_only_no_modification",),
        AgentRole.SECURITY: ("veto_authority_on_security",),
        AgentRole.REFACTOR: ("must_preserve_replay_audit",),
        AgentRole.DEPLOYMENT: ("requires_consensus",),
    }
    return constraints.get(role, ("default_restricted",))
