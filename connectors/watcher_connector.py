"""
Ciel — Watcher Connector (Phase 8)

Watcher trigger ≠ execution permission.
Detection is not authorization. Trigger must still pass gates.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)


class WatcherConnector:
    """Constitutional event monitoring.

    Detection ≠ Authorization. Triggers must pass gates.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.WATCHER:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.WATCHER,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.START_WATCH:
            path = request.target
            events = request.params.get("events", ["created", "modified"])
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.WATCHER,
                action=ConnectorAction.START_WATCH, success=True,
                post_state={"watching": path, "events": events},
                rationale=(
                    f"Watcher started on '{path}' for events: {events}. "
                    f"Detection only. Trigger does NOT grant execution permission."
                ),
            )

        if request.action == ConnectorAction.STOP_WATCH:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.WATCHER,
                action=ConnectorAction.STOP_WATCH, success=True,
                post_state={"watching": None},
                rationale=f"Watcher stopped for '{request.target}'.",
            )

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.WATCHER,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized watcher action.",
        )
