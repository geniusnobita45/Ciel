"""
Ciel — Permission Router (Phase 5)

Routes execution requests through constitutional permission validation.
Planner cannot self-authorize. Permission is binary: GRANTED or DENIED.
Partial permission does not exist.
"""

from __future__ import annotations

from autonomy.decision_models import PermissionDecision, RiskClass, ActionClassification

# ── Blocked Scopes ───────────────────────────────────────────

_BLOCKED_SCOPES: frozenset[str] = frozenset({
    "system_root",
    "registry",
    "credentials",
    "kernel",
    "bootloader",
})


class PermissionRouter:
    """Constitutional permission validation.

    Permission uncertainty = escalation.
    No silent fallback.
    """

    @staticmethod
    def evaluate(
        classification: ActionClassification,
        available_permissions: frozenset[str] | None = None,
        operator_approved: bool = False,
    ) -> PermissionDecision:
        """Evaluate permission for a classified action.

        Parameters:
            classification: The action's risk classification.
            available_permissions: Set of currently granted permission scopes.
            operator_approved: Whether operator has pre-approved this action.

        Returns:
            PermissionDecision — binary: granted or denied.
        """
        available = available_permissions or frozenset()
        required_scope = _derive_scope(classification)

        # Read-only actions always permitted
        if classification.risk_classes == (RiskClass.SAFE_READ_ONLY,):
            return PermissionDecision(
                granted=True,
                denied_reason=None,
                required_scope=required_scope,
                rationale="Read-only action. No permission required.",
            )

        # Check for blocked scopes
        if required_scope in _BLOCKED_SCOPES:
            return PermissionDecision(
                granted=False,
                denied_reason=f"Scope '{required_scope}' is permanently blocked by safety policy.",
                required_scope=required_scope,
                rationale="Blocked scope. No override except operator authority.",
            )

        # Destructive/irreversible without operator approval
        if classification.is_irreversible and not operator_approved:
            if required_scope not in available:
                return PermissionDecision(
                    granted=False,
                    denied_reason=(
                        f"Irreversible action requires scope '{required_scope}' "
                        f"which is not in available permissions. "
                        f"Operator approval required."
                    ),
                    required_scope=required_scope,
                    rationale="Irreversible action without operator approval denied.",
                )

        # Standard permission check
        if classification.requires_permission_validation:
            if required_scope not in available:
                return PermissionDecision(
                    granted=False,
                    denied_reason=f"Required scope '{required_scope}' not granted.",
                    required_scope=required_scope,
                    rationale="Required permission scope not available.",
                )

        return PermissionDecision(
            granted=True,
            denied_reason=None,
            required_scope=required_scope,
            rationale=f"Permission granted for scope '{required_scope}'.",
        )


def _derive_scope(classification: ActionClassification) -> str:
    """Derive the required permission scope from classification."""
    action = classification.action_type

    scope_map = {
        "file_deleter": "file_destructive",
        "directory_cleaner": "file_destructive",
        "temp_cleaner": "file_destructive",
        "permission_changer": "permission_modify",
        "webhook_sender": "external_api",
        "api_caller": "external_api",
        "config_writer": "system_config",
        "service_restarter": "system_service",
        "file_organizer": "file_modify",
        "file_mover": "file_modify",
        "file_copier": "file_modify",
        "downloads_organizer": "file_modify",
    }

    return scope_map.get(action, f"action_{action}")
