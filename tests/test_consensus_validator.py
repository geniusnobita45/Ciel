"""Phase 9 Tests: Consensus Validator"""
import pytest
from orchestration.consensus_validator import ConsensusValidator
from orchestration.orchestration_models import (
    AgentExecutionResult, AgentRole, DeploymentReadiness,
)


def _result(agent_id, role=AgentRole.CODE, success=True, errors=()):
    return AgentExecutionResult(
        agent_id=agent_id, role=role, task_description="test",
        success=success, errors=errors, rationale="test",
    )


class TestConsensusEvaluation:
    def test_full_consensus(self):
        c = ConsensusValidator.evaluate(
            "deploy", (
                _result("a1", AgentRole.CODE),
                _result("a2", AgentRole.TEST),
                _result("a3", AgentRole.REVIEW),
            ), security_approved=True, rollback_available=True,
        )
        assert c.reached
        assert len(c.approvals) == 3

    def test_rejection_breaks_consensus(self):
        c = ConsensusValidator.evaluate(
            "deploy", (
                _result("a1", AgentRole.CODE, success=True),
                _result("a2", AgentRole.TEST, success=False, errors=("fail",)),
            ), security_approved=True,
        )
        assert not c.reached

    def test_no_security_no_consensus(self):
        c = ConsensusValidator.evaluate(
            "deploy", (
                _result("a1"), _result("a2"),
            ), security_approved=False,
        )
        assert not c.reached

    def test_insufficient_approvals(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"),), security_approved=True,
        )
        assert not c.reached


class TestDeploymentReadiness:
    def test_ready_with_rollback(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=True,
        )
        assert c.deployment_ready == DeploymentReadiness.READY

    def test_blocked_without_security(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=False,
        )
        assert c.deployment_ready == DeploymentReadiness.BLOCKED

    def test_requires_operator_no_rollback(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=False,
        )
        assert c.deployment_ready == DeploymentReadiness.REQUIRES_OPERATOR


class TestDeploymentApproval:
    def test_full_approval(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=True,
        )
        a = ConsensusValidator.generate_deployment_approval(
            c, tests_passing=True, replay_plan_exists=True,
        )
        assert a.approved

    def test_no_tests_denied(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=True,
        )
        a = ConsensusValidator.generate_deployment_approval(
            c, tests_passing=False, replay_plan_exists=True,
        )
        assert not a.approved

    def test_no_replay_denied(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=True,
        )
        a = ConsensusValidator.generate_deployment_approval(
            c, tests_passing=True, replay_plan_exists=False,
        )
        assert not a.approved

    def test_operator_required_not_approved(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=True,
        )
        a = ConsensusValidator.generate_deployment_approval(
            c, tests_passing=True, replay_plan_exists=True,
            operator_required=True, operator_approved=False,
        )
        assert not a.approved

    def test_operator_approved(self):
        c = ConsensusValidator.evaluate(
            "deploy", (_result("a1"), _result("a2")),
            security_approved=True, rollback_available=True,
        )
        a = ConsensusValidator.generate_deployment_approval(
            c, tests_passing=True, replay_plan_exists=True,
            operator_required=True, operator_approved=True,
        )
        assert a.approved


class TestProperties:
    def test_frozen_consensus(self):
        c = ConsensusValidator.evaluate("t", (_result("a1"), _result("a2")),
                                         security_approved=True)
        with pytest.raises(AttributeError):
            c.reached = False

    def test_frozen_approval(self):
        c = ConsensusValidator.evaluate("t", (_result("a1"), _result("a2")),
                                         security_approved=True, rollback_available=True)
        a = ConsensusValidator.generate_deployment_approval(c, True, True)
        with pytest.raises(AttributeError):
            a.approved = False

    def test_has_rationale(self):
        c = ConsensusValidator.evaluate("t", (_result("a1"),), security_approved=True)
        assert c.rationale

    def test_has_constitutional_basis(self):
        c = ConsensusValidator.evaluate("t", (_result("a1"),), security_approved=True)
        assert c.constitutional_basis
