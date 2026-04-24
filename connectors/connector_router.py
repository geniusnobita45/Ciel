"""
Ciel — Connector Router (Phase 8)

Routes connector requests to the correct connector after classification.
Every connector is untrusted by default (LAW-02).
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction,
    ConnectorClassification,
    ConnectorRequest,
    ConnectorRiskLevel,
    ConnectorType,
)

# ── Risk Classification Map ─────────────────────────────────

_RISK_MAP: dict[ConnectorAction, ConnectorRiskLevel] = {
    # Filesystem
    ConnectorAction.READ_METADATA: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.COPY: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.MOVE: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.RENAME: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.ORGANIZE: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.ARCHIVE: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.BACKUP: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.QUARANTINE_DELETE: ConnectorRiskLevel.DESTRUCTIVE,
    # Process
    ConnectorAction.INSPECT_PROCESS: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.MONITOR_STARTUP: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.TERMINATE_PROCESS: ConnectorRiskLevel.DESTRUCTIVE,
    # Shell
    ConnectorAction.INSPECT_ENVIRONMENT: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.EXECUTE_ALLOWLISTED: ConnectorRiskLevel.DESTRUCTIVE,
    # Browser
    ConnectorAction.NAVIGATE: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.EXTRACT_DATA: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.FILL_FORM: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.SUBMIT_FORM: ConnectorRiskLevel.EXTERNAL_MUTATION,
    # Email
    ConnectorAction.CLASSIFY_EMAIL: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.DRAFT_EMAIL: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.SEND_EMAIL: ConnectorRiskLevel.EXTERNAL_MUTATION,
    ConnectorAction.UNSUBSCRIBE: ConnectorRiskLevel.EXTERNAL_MUTATION,
    # API
    ConnectorAction.API_REQUEST: ConnectorRiskLevel.EXTERNAL_MUTATION,
    # Scheduler
    ConnectorAction.SCHEDULE_TASK: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    ConnectorAction.CANCEL_TASK: ConnectorRiskLevel.REVERSIBLE_MUTATION,
    # Watcher
    ConnectorAction.START_WATCH: ConnectorRiskLevel.READ_ONLY,
    ConnectorAction.STOP_WATCH: ConnectorRiskLevel.READ_ONLY,
    # Vault
    ConnectorAction.RETRIEVE_SCOPED_TOKEN: ConnectorRiskLevel.CREDENTIAL_ACCESS,
    ConnectorAction.STORE_SECRET: ConnectorRiskLevel.CREDENTIAL_ACCESS,
}

_DESTRUCTIVE_RISKS: frozenset[ConnectorRiskLevel] = frozenset({
    ConnectorRiskLevel.DESTRUCTIVE,
    ConnectorRiskLevel.EXTERNAL_MUTATION,
    ConnectorRiskLevel.CREDENTIAL_ACCESS,
})


class ConnectorRouter:
    """Routes and classifies connector requests.

    LAW-02: Every connector is untrusted by default.
    """

    @staticmethod
    def classify(request: ConnectorRequest) -> ConnectorClassification:
        """Classify a connector request by risk level and requirements."""
        risk = _RISK_MAP.get(request.action, ConnectorRiskLevel.DESTRUCTIVE)

        is_destructive = risk in _DESTRUCTIVE_RISKS
        is_mutation = risk != ConnectorRiskLevel.READ_ONLY

        return ConnectorClassification(
            connector_type=request.connector_type,
            action=request.action,
            risk_level=risk,
            requires_checkpoint=is_destructive,
            requires_rollback_declaration=is_destructive,
            requires_replay_capture=is_mutation,
            requires_permission=is_mutation,
            rationale=(
                f"Action {request.action.value} on {request.connector_type.value}: "
                f"risk={risk.value}. "
                f"{'Destructive — checkpoint+rollback+replay required.' if is_destructive else ''}"
                f"{'Mutation — replay+permission required.' if is_mutation and not is_destructive else ''}"
                f"{'Read-only — minimal requirements.' if not is_mutation else ''}"
            ),
        )

    @staticmethod
    def resolve_connector(connector_type: ConnectorType) -> str:
        """Resolve which connector module handles a type."""
        return f"{connector_type.value.lower()}_connector"
