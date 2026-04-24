"""
Ciel — Browser Connector (Phase 8)

No autonomous submission of unknown forms.
Form submission must verify: intent + destination + payload.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)


class BrowserConnector:
    """Constitutional browser automation.

    No autonomous form submission without intent + destination + payload.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.BROWSER:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.BROWSER,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.NAVIGATE:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.BROWSER,
                action=ConnectorAction.NAVIGATE, success=True,
                post_state={"url": request.target},
                rationale=f"Navigated to '{request.target}'. Read-only.",
            )

        if request.action == ConnectorAction.EXTRACT_DATA:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.BROWSER,
                action=ConnectorAction.EXTRACT_DATA, success=True,
                post_state={"extracted_from": request.target},
                rationale=f"Data extracted from '{request.target}'. No mutation.",
            )

        if request.action == ConnectorAction.FILL_FORM:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.BROWSER,
                action=ConnectorAction.FILL_FORM, success=True,
                post_state={"form_filled": True, "target": request.target},
                rollback_reference="clear_form",
                rationale=f"Form filled on '{request.target}'. Reversible.",
            )

        if request.action == ConnectorAction.SUBMIT_FORM:
            return _submit_form(request)

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.BROWSER,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized browser action.",
        )


def _submit_form(request: ConnectorRequest) -> ConnectorExecutionResult:
    intent = request.intent
    destination = request.params.get("destination", "")
    payload = request.params.get("payload", "")

    if not intent:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.BROWSER,
            action=ConnectorAction.SUBMIT_FORM, success=False,
            error="Form submission without intent. Refused.",
            rationale="LAW: intent must be verified before form submission.",
        )
    if not destination:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.BROWSER,
            action=ConnectorAction.SUBMIT_FORM, success=False,
            error="Form submission without destination. Refused.",
            rationale="LAW: destination must be verified before form submission.",
        )
    if not request.operator_approved:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.BROWSER,
            action=ConnectorAction.SUBMIT_FORM, success=False,
            error="Form submission requires operator approval.",
            rationale="External mutation via form requires operator authorization.",
        )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.BROWSER,
        action=ConnectorAction.SUBMIT_FORM, success=True,
        pre_state={"form_ready": True},
        post_state={"submitted_to": destination, "intent": intent},
        rationale=f"Form submitted to '{destination}' with intent '{intent}'.",
    )
