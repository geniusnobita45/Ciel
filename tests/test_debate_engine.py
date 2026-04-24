"""Phase 9 Tests: Debate Engine"""
import pytest
from orchestration.debate_engine import DebateEngine
from orchestration.orchestration_models import (
    AgentProposal, AgentRole, DebateOutcome,
)


def _proposal(agent_id, role, proposal="approach A", risk="low", rationale="safe"):
    return AgentProposal(agent_id=agent_id, role=role, proposal=proposal,
                         risk_assessment=risk, rationale=rationale)


class TestMinimumParticipants:
    def test_single_proposal_deadlock(self):
        d = DebateEngine.conduct("topic", (_proposal("a1", AgentRole.CODE),))
        assert d.outcome == DebateOutcome.DEADLOCK

    def test_two_proposals_valid(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE),
            _proposal("a2", AgentRole.TEST),
        ))
        assert d.outcome != DebateOutcome.DEADLOCK


class TestConsensus:
    def test_agreement_is_consensus(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE, "same approach", "low"),
            _proposal("a2", AgentRole.TEST, "same approach", "low"),
        ))
        assert d.outcome == DebateOutcome.CONSENSUS
        assert d.winning_proposal is not None

    def test_consensus_has_rationale(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE, "X", "low"),
            _proposal("a2", AgentRole.TEST, "X", "low"),
        ))
        assert d.rationale


class TestDisagreement:
    def test_different_approaches(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE, "approach A", "low"),
            _proposal("a2", AgentRole.REVIEW, "approach B", "medium"),
        ))
        assert d.outcome == DebateOutcome.DISAGREEMENT
        assert len(d.disagreements) > 0

    def test_resolved_by_reviewer(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE, "approach A", "low"),
            _proposal("a2", AgentRole.REVIEW, "approach B", "medium"),
        ))
        assert d.winning_proposal is not None


class TestSecurityVeto:
    def test_security_veto_wins(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE, "deploy now", "low"),
            _proposal("a2", AgentRole.SECURITY, "veto deployment",
                       "VETO: critical vulnerability", "unsafe"),
        ))
        assert d.outcome == DebateOutcome.VETO
        assert d.vetoing_agent == "a2"
        assert d.veto_reason

    def test_security_non_veto_normal(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE, "same", "low"),
            _proposal("a2", AgentRole.SECURITY, "same", "approved"),
        ))
        assert d.outcome != DebateOutcome.VETO


class TestForceChallenge:
    def test_challenge_created(self):
        original = _proposal("a1", AgentRole.CODE, "approach A", "low")
        challenge = DebateEngine.force_challenge(original)
        assert challenge.role == AgentRole.SECURITY
        assert "Challenge" in challenge.proposal

    def test_challenge_references_original(self):
        original = _proposal("a1", AgentRole.CODE, "deploy", "low", "fast deploy")
        challenge = DebateEngine.force_challenge(original)
        assert "deploy" in challenge.proposal.lower()


class TestDebateProperties:
    def test_frozen(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE),
            _proposal("a2", AgentRole.TEST),
        ))
        with pytest.raises(AttributeError):
            d.outcome = DebateOutcome.CONSENSUS

    def test_has_constitutional_basis(self):
        d = DebateEngine.conduct("topic", (
            _proposal("a1", AgentRole.CODE),
            _proposal("a2", AgentRole.TEST),
        ))
        assert d.constitutional_basis

    def test_deterministic(self):
        props = (
            _proposal("a1", AgentRole.CODE, "X", "low"),
            _proposal("a2", AgentRole.TEST, "X", "low"),
        )
        d1 = DebateEngine.conduct("topic", props)
        d2 = DebateEngine.conduct("topic", props)
        assert d1.outcome == d2.outcome
