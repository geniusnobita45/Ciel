"""
Ciel — Connector Permissions (Phase 8)

Permission scoping for connector actions.
Trust must be verified per action. Never inherited (LAW-02).
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction,
    ConnectorClassification,
    ConnectorPermission,
    ConnectorRiskLevel,
    ConnectorType,
)

# Scope requirements by risk level
_SCOPE_MAP: dict[ConnectorRiskLevel, str] = {
    ConnectorRiskLevel.READ_ONLY: "read",
    ConnectorRiskLevel.REVERSIBLE_MUTATION: "write",
    ConnectorRiskLevel.DESTRUCTIVE: "destructive",
    ConnectorRiskLevel.EXTERNAL_MUTATION: "external",
    ConnectorRiskLevel.CREDENTIAL_ACCESS: "vault",
}

# Actions requiring operator approval regardless of permissions
_OPERATOR_REQUIRED: frozenset[ConnectorAction] = frozenset({
    ConnectorAction.SEND_EMAIL,
    ConnectorAction.SUBMIT_FORM,
    ConnectorAction.TERMINATE_PROCESS,
    ConnectorAction.EXECUTE_ALLOWLISTED,
    ConnectorAction.STORE_SECRET,
})


class ConnectorPermissions:
    """Permission validation for connector actions.

    LAW-02: Every connector is untrusted.
    Trust is verified per action, never inherited.
    """

    @staticmethod
    def validate(
        classification: ConnectorClassification,
        available_scopes: frozenset[str] | None = None,
        operator_approved: bool = False,
    ) -> ConnectorPermission:
        """Validate permissions for a connector action."""
        available = available_scopes or frozenset()
        required_scope = _SCOPE_MAP.get(classification.risk_level, "destructive")

        # Read-only always granted
        if classification.risk_level == ConnectorRiskLevel.READ_ONLY:
            return ConnectorPermission(
                granted=True,
                connector_type=classification.connector_type,
                action=classification.action,
                required_scope=required_scope,
                rationale="Read-only action. No permission required.",
            )

        # Operator-required actions
        if classification.action in _OPERATOR_REQUIRED and not operator_approved:
            return ConnectorPermission(
                granted=False,
                connector_type=classification.connector_type,
                action=classification.action,
                required_scope=required_scope,
                denied_reason=(
                    f"Action {classification.action.value} requires explicit operator approval."
                ),
                rationale="Operator-required action denied without approval.",
            )

        # Scope check
        if required_scope not in available:
            return ConnectorPermission(
                granted=False,
                connector_type=classification.connector_type,
                action=classification.action,
                required_scope=required_scope,
                denied_reason=f"Missing required scope: '{required_scope}'.",
                rationale=f"Scope '{required_scope}' not in available scopes.",
            )

        return ConnectorPermission(
            granted=True,
            connector_type=classification.connector_type,
            action=classification.action,
            required_scope=required_scope,
            rationale=f"Permission granted. Scope '{required_scope}' available.",
        )
