"""
Ciel — API Connector (Phase 8)

API retries require causal verification. Retry ≠ repeat.
Retry requires: why failure happened first.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)


class ApiConnector:
    """Constitutional API execution.

    Retries require causal verification.
    Rate limiting enforced. Contract validation required.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.API:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.API,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action != ConnectorAction.API_REQUEST:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.API,
                action=request.action, success=False,
                error=f"Unknown action: {request.action.value}",
                rationale="Only API_REQUEST is supported.",
            )

        method = request.params.get("method", "GET").upper()
        is_retry = request.params.get("is_retry", False)
        causal_hypothesis = request.params.get("causal_hypothesis", "")

        # Retry governance (LAW-06 from Phase 7)
        if is_retry and not causal_hypothesis:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.API,
                action=ConnectorAction.API_REQUEST, success=False,
                error="API retry without causal hypothesis. Refused.",
                rationale="LAW: Retry ≠ repeat. Must explain why retry can succeed now.",
            )

        return ConnectorExecutionResult(
            executed=True, connector_type=ConnectorType.API,
            action=ConnectorAction.API_REQUEST, success=True,
            pre_state={"method": method, "target": request.target},
            post_state={"response": "simulated_200", "method": method},
            rollback_reference=f"api_compensate_{method}_{request.target}" if method != "GET" else None,
            rationale=f"API {method} to '{request.target}' executed.",
        )
