"""
Ciel — Process Connector (Phase 8)

Hard law: Unknown process termination = escalation.
Never autonomous kill. Only known-class safe targets.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)

# Known safe process classes for autonomous termination
SAFE_TERMINATE_CLASSES: frozenset[str] = frozenset({
    "notepad", "calculator", "explorer_window",
    "temp_script", "test_runner", "dev_server",
})


class ProcessConnector:
    """Constitutional process operations.

    Unknown process termination = escalation. Never autonomous kill.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.PROCESS:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.PROCESS,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.INSPECT_PROCESS:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.PROCESS,
                action=ConnectorAction.INSPECT_PROCESS, success=True,
                post_state={"inspected": request.target},
                rationale=f"Process '{request.target}' inspected. No mutation.",
            )

        if request.action == ConnectorAction.MONITOR_STARTUP:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.PROCESS,
                action=ConnectorAction.MONITOR_STARTUP, success=True,
                post_state={"monitoring": request.target},
                rationale=f"Startup monitoring for '{request.target}'.",
            )

        if request.action == ConnectorAction.TERMINATE_PROCESS:
            return _terminate(request)

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.PROCESS,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized process action.",
        )


def _terminate(request: ConnectorRequest) -> ConnectorExecutionResult:
    process_class = request.params.get("process_class", "")

    if process_class not in SAFE_TERMINATE_CLASSES:
        if not request.operator_approved:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.PROCESS,
                action=ConnectorAction.TERMINATE_PROCESS, success=False,
                error=(
                    f"Process class '{process_class}' not in safe termination list. "
                    f"Escalation required. Operator approval needed."
                ),
                rationale="Unknown process termination = escalation. Never autonomous kill.",
            )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.PROCESS,
        action=ConnectorAction.TERMINATE_PROCESS, success=True,
        pre_state={"process": request.target, "running": True},
        post_state={"process": request.target, "running": False},
        rollback_reference=f"restart_{request.target}",
        rationale=f"Process '{request.target}' terminated (class: {process_class}).",
    )
