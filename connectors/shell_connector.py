"""
Ciel — Shell Connector (Phase 8)

Most dangerous connector. Raw unrestricted shell access is FORBIDDEN.
Only allowlisted command families with rollback declarations.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)
from connectors.connector_sandbox import SHELL_ALLOWLIST, SHELL_BLOCKLIST


class ShellConnector:
    """Constitutional shell execution.

    Raw unrestricted shell access is forbidden.
    Only allowlisted command families.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.SHELL:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.SHELL,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.INSPECT_ENVIRONMENT:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.SHELL,
                action=ConnectorAction.INSPECT_ENVIRONMENT, success=True,
                post_state={"inspected": True},
                rationale="Environment inspected. No mutation.",
            )

        if request.action == ConnectorAction.EXECUTE_ALLOWLISTED:
            return _execute_allowlisted(request)

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.SHELL,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized shell action.",
        )


def _execute_allowlisted(request: ConnectorRequest) -> ConnectorExecutionResult:
    command = request.params.get("command", "")
    cmd_lower = command.lower().strip()

    if not command:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.SHELL,
            action=ConnectorAction.EXECUTE_ALLOWLISTED, success=False,
            error="Empty command.", rationale="No command provided.",
        )

    # Blocklist check
    for blocked in SHELL_BLOCKLIST:
        if blocked in cmd_lower:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.SHELL,
                action=ConnectorAction.EXECUTE_ALLOWLISTED, success=False,
                error=f"BLOCKED: Command contains '{blocked}'.",
                rationale=f"Shell blocklist violation: '{blocked}'.",
            )

    # Allowlist check
    base_cmd = cmd_lower.split()[0] if cmd_lower.split() else ""
    if base_cmd not in SHELL_ALLOWLIST:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.SHELL,
            action=ConnectorAction.EXECUTE_ALLOWLISTED, success=False,
            error=f"Command '{base_cmd}' not in allowlist.",
            rationale=f"Shell allowlist violation. '{base_cmd}' not permitted.",
        )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.SHELL,
        action=ConnectorAction.EXECUTE_ALLOWLISTED, success=True,
        pre_state={"command": command},
        post_state={"executed": command, "result": "simulated_output"},
        rollback_reference=f"shell_undo_{base_cmd}",
        rationale=f"Allowlisted command '{base_cmd}' executed.",
    )
