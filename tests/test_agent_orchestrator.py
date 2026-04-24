"""Phase 9 Tests: Agent Orchestrator"""
import pytest
from orchestration.agent_orchestrator import (
    AgentOrchestrator, MAX_CONCURRENT_AGENTS, MAX_SPAWN_DEPTH,
)
from orchestration.orchestration_models import AgentRole, AgentSpawnRequest


def _spawn(role=AgentRole.CODE, depth=0, parent=None):
    return AgentSpawnRequest(
        role=role, task_description="test task",
        parent_agent_id=parent, spawn_depth=depth,
    )


class TestSpawnLimits:
    def test_normal_spawn_allowed(self):
        a = AgentOrchestrator.spawn(_spawn())
        assert a.authorized
        assert a.agent_id.startswith("agent-code-")

    def test_depth_exceeded_blocked(self):
        a = AgentOrchestrator.spawn(_spawn(depth=MAX_SPAWN_DEPTH + 1))
        assert not a.authorized
        assert "LAW-01" in a.rationale

    def test_max_depth_allowed(self):
        a = AgentOrchestrator.spawn(_spawn(depth=MAX_SPAWN_DEPTH))
        assert a.authorized

    def test_concurrency_exceeded_blocked(self):
        a = AgentOrchestrator.spawn(_spawn(), current_agent_count=MAX_CONCURRENT_AGENTS)
        assert not a.authorized
        assert "LAW-01" in a.rationale

    def test_concurrency_at_limit_blocked(self):
        a = AgentOrchestrator.spawn(_spawn(), current_agent_count=MAX_CONCURRENT_AGENTS)
        assert not a.authorized


class TestRecursiveSpawning:
    def test_recursive_spawn_blocked(self):
        a = AgentOrchestrator.spawn(_spawn(parent="parent-1"))
        assert not a.authorized
        assert "Recursive" in a.rationale

    def test_recursive_spawn_allowed_if_explicit(self):
        a = AgentOrchestrator.spawn(_spawn(parent="parent-1"), allow_recursive=True)
        assert a.authorized


class TestRolePermissions:
    def test_architect_no_execution(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.ARCHITECT))
        assert "no_direct_execution" in a.constraints

    def test_code_no_deployment(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.CODE))
        assert "no_deployment_authority" in a.constraints

    def test_security_veto_authority(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.SECURITY))
        assert "veto" in str(a.permissions)

    def test_deployment_requires_consensus(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.DEPLOYMENT))
        assert "requires_consensus" in a.constraints

    def test_test_agent_not_authority(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.TEST))
        assert "passing_tests_not_constitutional_approval" in a.constraints

    def test_debug_patch_verification(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.DEBUG))
        assert "patch_requires_verification" in a.constraints

    def test_refactor_preserves_audit(self):
        a = AgentOrchestrator.spawn(_spawn(AgentRole.REFACTOR))
        assert "must_preserve_replay_audit" in a.constraints


class TestSpawnBudget:
    def test_within_budget(self):
        ok, msg = AgentOrchestrator.validate_spawn_budget(
            (AgentRole.CODE, AgentRole.TEST), 0)
        assert ok

    def test_over_budget(self):
        roles = tuple(AgentRole.CODE for _ in range(MAX_CONCURRENT_AGENTS + 1))
        ok, msg = AgentOrchestrator.validate_spawn_budget(roles, 0)
        assert not ok

    def test_partial_budget(self):
        ok, msg = AgentOrchestrator.validate_spawn_budget(
            (AgentRole.CODE,), MAX_CONCURRENT_AGENTS - 1)
        assert ok


class TestSpawnProperties:
    def test_frozen(self):
        a = AgentOrchestrator.spawn(_spawn())
        with pytest.raises(AttributeError):
            a.authorized = False

    def test_has_rationale(self):
        a = AgentOrchestrator.spawn(_spawn())
        assert a.rationale

    def test_unique_ids(self):
        a1 = AgentOrchestrator.spawn(_spawn())
        a2 = AgentOrchestrator.spawn(_spawn())
        assert a1.agent_id != a2.agent_id
