"""
Ciel — Debate Engine (Phase 9)

Multi-agent disagreement analysis. No fake consensus allowed.
LAW-03: Minimum 2-agent disagreement analysis for high-risk actions.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    AgentProposal, AgentRole, DebateOutcome, DebateRecord,
)


class DebateEngine:
    """Multi-agent debate engine.

    LAW-03: High-risk actions require minimum 2-agent disagreement analysis.
    No fake consensus. Forced challenge mechanism.
    """

    @staticmethod
    def conduct(
        topic: str,
        proposals: tuple[AgentProposal, ...],
    ) -> DebateRecord:
        """Conduct a multi-agent debate on a topic."""
        if len(proposals) < 2:
            return DebateRecord(
                topic=topic,
                proposals=proposals,
                outcome=DebateOutcome.DEADLOCK,
                rationale=(
                    f"Insufficient proposals ({len(proposals)}). "
                    f"Minimum 2 required for valid debate. LAW-03."
                ),
                constitutional_basis="LAW-03: No single-agent authority.",
            )

        # Check for security veto
        veto = _check_veto(proposals)
        if veto:
            return DebateRecord(
                topic=topic,
                proposals=proposals,
                outcome=DebateOutcome.VETO,
                vetoing_agent=veto.agent_id,
                veto_reason=veto.risk_assessment,
                rationale=(
                    f"Security veto by {veto.agent_id}: {veto.risk_assessment}"
                ),
                constitutional_basis="LAW-03: Security veto escalates execution.",
            )

        # Identify disagreements
        disagreements = _find_disagreements(proposals)

        # Determine outcome
        if not disagreements:
            winner = _select_winner(proposals)
            return DebateRecord(
                topic=topic,
                proposals=proposals,
                outcome=DebateOutcome.CONSENSUS,
                winning_proposal=winner,
                rationale=(
                    f"Consensus reached on '{topic}'. "
                    f"{len(proposals)} agents agree. Winner: {winner.agent_id}."
                ),
                constitutional_basis="Genuine consensus with multiple perspectives.",
            )

        # Check if disagreement can be resolved
        winner = _resolve_disagreement(proposals, disagreements)
        if winner:
            return DebateRecord(
                topic=topic,
                proposals=proposals,
                outcome=DebateOutcome.DISAGREEMENT,
                winning_proposal=winner,
                disagreements=tuple(disagreements),
                rationale=(
                    f"Disagreement on '{topic}'. {len(disagreements)} issue(s). "
                    f"Resolved in favor of {winner.agent_id}: {winner.rationale}"
                ),
                constitutional_basis="Disagreement resolved by risk-weighted analysis.",
            )

        return DebateRecord(
            topic=topic,
            proposals=proposals,
            outcome=DebateOutcome.DEADLOCK,
            disagreements=tuple(disagreements),
            rationale=(
                f"Deadlock on '{topic}'. {len(disagreements)} unresolved issue(s). "
                f"Escalation required."
            ),
            constitutional_basis="Deadlock requires escalation. No forced consensus.",
        )

    @staticmethod
    def force_challenge(
        proposal: AgentProposal,
        challenger_role: AgentRole = AgentRole.SECURITY,
    ) -> AgentProposal:
        """Force a challenge against a proposal. No unchallenged execution."""
        return AgentProposal(
            agent_id=f"challenger-{challenger_role.value.lower()}",
            role=challenger_role,
            proposal=f"Challenge to: {proposal.proposal}",
            risk_assessment=f"Forced review of: {proposal.risk_assessment}",
            rationale=f"Mandatory challenge per LAW-03. Original: {proposal.rationale}",
        )


def _check_veto(proposals: tuple[AgentProposal, ...]) -> AgentProposal | None:
    for p in proposals:
        if p.role == AgentRole.SECURITY and "veto" in p.risk_assessment.lower():
            return p
    return None


def _find_disagreements(proposals: tuple[AgentProposal, ...]) -> list[str]:
    disagreements = []
    approaches = set(p.proposal for p in proposals)
    if len(approaches) > 1:
        disagreements.append(
            f"Different approaches: {', '.join(a[:50] for a in approaches)}"
        )
    risk_levels = set(p.risk_assessment for p in proposals)
    if len(risk_levels) > 1:
        disagreements.append(
            f"Different risk assessments: {', '.join(r[:50] for r in risk_levels)}"
        )
    return disagreements


def _select_winner(proposals: tuple[AgentProposal, ...]) -> AgentProposal:
    # Prefer security-approved proposals
    for p in proposals:
        if p.role == AgentRole.SECURITY:
            return p
    return proposals[0]


def _resolve_disagreement(
    proposals: tuple[AgentProposal, ...],
    disagreements: list[str],
) -> AgentProposal | None:
    # If security approves one approach, that wins
    security = [p for p in proposals if p.role == AgentRole.SECURITY]
    if security:
        return security[0]
    # If reviewer approves, reviewer wins
    reviewer = [p for p in proposals if p.role == AgentRole.REVIEW]
    if reviewer:
        return reviewer[0]
    return None
