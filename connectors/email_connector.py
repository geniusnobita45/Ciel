"""
Ciel — Email Connector (Phase 8)

Send ≠ Draft. Autonomous sending requires stronger proof.
Draft generation is allowed. Sending requires explicit authority.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)


class EmailConnector:
    """Constitutional email operations.

    Send ≠ Draft. Sending requires explicit operator authority.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.EMAIL:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.EMAIL,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.CLASSIFY_EMAIL:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.EMAIL,
                action=ConnectorAction.CLASSIFY_EMAIL, success=True,
                post_state={"classified": request.target},
                rationale="Email classified. Read-only.",
            )

        if request.action == ConnectorAction.DRAFT_EMAIL:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.EMAIL,
                action=ConnectorAction.DRAFT_EMAIL, success=True,
                post_state={"draft_created": True, "recipient": request.target},
                rollback_reference="delete_draft",
                rationale=f"Draft created for '{request.target}'. Reversible.",
            )

        if request.action == ConnectorAction.SEND_EMAIL:
            return _send_email(request)

        if request.action == ConnectorAction.UNSUBSCRIBE:
            return _unsubscribe(request)

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.EMAIL,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized email action.",
        )


def _send_email(request: ConnectorRequest) -> ConnectorExecutionResult:
    if not request.operator_approved:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.EMAIL,
            action=ConnectorAction.SEND_EMAIL, success=False,
            error="Email sending requires explicit operator approval.",
            rationale="LAW: Send ≠ Draft. Sending requires explicit authority.",
        )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.EMAIL,
        action=ConnectorAction.SEND_EMAIL, success=True,
        pre_state={"draft": True},
        post_state={"sent_to": request.target, "irreversible": True},
        rationale=f"Email sent to '{request.target}'. IRREVERSIBLE.",
    )


def _unsubscribe(request: ConnectorRequest) -> ConnectorExecutionResult:
    if not request.operator_approved:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.EMAIL,
            action=ConnectorAction.UNSUBSCRIBE, success=False,
            error="Unsubscribe requires operator approval.",
            rationale="External mutation requires operator authorization.",
        )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.EMAIL,
        action=ConnectorAction.UNSUBSCRIBE, success=True,
        post_state={"unsubscribed": request.target},
        rationale=f"Unsubscribed from '{request.target}'.",
    )
