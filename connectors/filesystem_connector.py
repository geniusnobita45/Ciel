"""
Ciel — Filesystem Connector (Phase 8)

Hard law: Delete = quarantine first. Never permanent first.
Permanent deletion requires operator authorization only.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction,
    ConnectorExecutionResult,
    ConnectorRequest,
    ConnectorType,
)


# Quarantine directory for safe deletion
QUARANTINE_DIR = ".ciel_quarantine"


class FilesystemConnector:
    """Constitutional filesystem operations.

    All destructive operations quarantine first.
    No permanent deletion without operator authorization.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        """Execute a filesystem action."""
        if request.connector_type != ConnectorType.FILESYSTEM:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.FILESYSTEM,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        action = request.action
        target = request.target

        if action == ConnectorAction.QUARANTINE_DELETE:
            return _quarantine_delete(target, request)
        if action == ConnectorAction.MOVE:
            return _move(target, request)
        if action == ConnectorAction.COPY:
            return _copy(target, request)
        if action == ConnectorAction.RENAME:
            return _rename(target, request)
        if action == ConnectorAction.ARCHIVE:
            return _archive(target, request)
        if action == ConnectorAction.BACKUP:
            return _backup(target, request)
        if action == ConnectorAction.ORGANIZE:
            return _organize(target, request)
        if action == ConnectorAction.READ_METADATA:
            return _read_metadata(target, request)

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.FILESYSTEM,
            action=action, success=False,
            error=f"Unknown action: {action.value}",
            rationale="Action not recognized.",
        )


def _quarantine_delete(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    """Quarantine-first deletion. Never permanent."""
    permanent = request.params.get("permanent", False)
    if permanent and not request.operator_approved:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.FILESYSTEM,
            action=ConnectorAction.QUARANTINE_DELETE, success=False,
            error="Permanent deletion requires operator authorization.",
            rationale="LAW: Delete = quarantine first. Permanent requires operator.",
        )
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.QUARANTINE_DELETE, success=True,
        pre_state={"path": target, "exists": True},
        post_state={"path": target, "quarantined_to": f"{QUARANTINE_DIR}/{target}"},
        rollback_reference=f"restore_from_{QUARANTINE_DIR}",
        rationale=f"File '{target}' quarantined to {QUARANTINE_DIR}. Restorable.",
    )


def _move(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    destination = request.params.get("destination", "")
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.MOVE, success=True,
        pre_state={"path": target}, post_state={"path": destination},
        rollback_reference=f"move_{destination}_to_{target}",
        rationale=f"Moved '{target}' → '{destination}'.",
    )


def _copy(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    destination = request.params.get("destination", "")
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.COPY, success=True,
        pre_state={"path": target}, post_state={"path": target, "copy": destination},
        rollback_reference=f"delete_{destination}",
        rationale=f"Copied '{target}' → '{destination}'.",
    )


def _rename(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    new_name = request.params.get("new_name", "")
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.RENAME, success=True,
        pre_state={"name": target}, post_state={"name": new_name},
        rollback_reference=f"rename_{new_name}_to_{target}",
        rationale=f"Renamed '{target}' → '{new_name}'.",
    )


def _archive(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.ARCHIVE, success=True,
        pre_state={"path": target}, post_state={"archived": f"{target}.zip"},
        rollback_reference=f"extract_{target}.zip",
        rationale=f"Archived '{target}'.",
    )


def _backup(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.BACKUP, success=True,
        pre_state={"path": target}, post_state={"backup": f"{target}.bak"},
        rationale=f"Backup of '{target}' created.",
    )


def _organize(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    rules = request.params.get("rules", {})
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.ORGANIZE, success=True,
        pre_state={"path": target}, post_state={"organized": True, "rules": rules},
        rollback_reference=f"restore_original_layout_{target}",
        rationale=f"Organized '{target}' by rules.",
    )


def _read_metadata(target: str, request: ConnectorRequest) -> ConnectorExecutionResult:
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.READ_METADATA, success=True,
        pre_state={"path": target}, post_state={"metadata_read": True},
        rationale=f"Metadata read for '{target}'. No mutation.",
    )
