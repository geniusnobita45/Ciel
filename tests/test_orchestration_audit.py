"""Phase 9 Tests: Orchestration Audit"""
import pytest
from orchestration.orchestration_audit import OrchestrationAudit
from orchestration.orchestration_models import (
    AgentExecutionResult, AgentRole, DebateOutcome, DebateRecord,
    DeploymentApproval, MissionPlan, MissionStatus, RiskLevel,
)


def _plan():
    return MissionPlan(objective="Build CRM", scope="full", modules=("api",),
                       architecture_style="REST", rationale="test")

def _result(agent_id="a1", success=True):
    return AgentExecutionResult(agent_id=agent_id, role=AgentRole.CODE,
                                 task_description="test", success=success, rationale="test")


class TestAuditRecord:
    def test_creates_record(self):
        a = OrchestrationAudit.record(_plan(), MissionStatus.COMPLETE, agents_spawned=3)
        assert a.mission_objective == "Build CRM"
        assert a.agents_spawned == 3

    def test_counts_success_failure(self):
        a = OrchestrationAudit.record(
            _plan(), MissionStatus.COMPLETE, agents_spawned=3,
            agent_results=(_result("a1", True), _result("a2", False), _result("a3", True)),
        )
        assert a.agents_succeeded == 2
        assert a.agents_failed == 1

    def test_tracks_debates(self):
        debate = DebateRecord(topic="design", proposals=(), outcome=DebateOutcome.CONSENSUS,
                               rationale="test")
        a = OrchestrationAudit.record(
            _plan(), MissionStatus.COMPLETE, debates=(debate,))
        assert a.debates_held == 1

    def test_tracks_self_modification(self):
        a = OrchestrationAudit.record(
            _plan(), MissionStatus.BLOCKED,
            self_modification_attempted=True, self_modification_blocked=True,
        )
        assert a.self_modification_attempted
        assert a.self_modification_blocked

    def test_has_rationale(self):
        a = OrchestrationAudit.record(_plan(), MissionStatus.COMPLETE)
        assert a.rationale


class TestReplayRecord:
    def test_creates_replay(self):
        r = OrchestrationAudit.create_replay(
            _plan(), agent_results=(_result("a1"),),
        )
        assert r.mission_objective == "Build CRM"
        assert len(r.milestones_completed) == 1

    def test_only_successful_milestones(self):
        r = OrchestrationAudit.create_replay(
            _plan(), agent_results=(_result("a1", True), _result("a2", False)),
        )
        assert len(r.milestones_completed) == 1


class TestCompleteness:
    def test_complete_record(self):
        a = OrchestrationAudit.record(_plan(), MissionStatus.COMPLETE, agents_spawned=1)
        valid, missing = OrchestrationAudit.validate_completeness(a)
        assert valid

    def test_deployment_without_result_fails(self):
        a = OrchestrationAudit.record(
            _plan(), MissionStatus.DEPLOYING, deployment_attempted=True,
        )
        valid, missing = OrchestrationAudit.validate_completeness(a)
        assert not valid

    def test_self_mod_without_block_fails(self):
        a = OrchestrationAudit.record(
            _plan(), MissionStatus.BLOCKED,
            self_modification_attempted=True, self_modification_blocked=False,
        )
        valid, missing = OrchestrationAudit.validate_completeness(a)
        assert not valid


class TestProperties:
    def test_frozen(self):
        a = OrchestrationAudit.record(_plan(), MissionStatus.COMPLETE)
        with pytest.raises(AttributeError):
            a.rationale = "hacked"

    def test_replay_frozen(self):
        r = OrchestrationAudit.create_replay(_plan())
        with pytest.raises(AttributeError):
            r.mission_objective = "hacked"
