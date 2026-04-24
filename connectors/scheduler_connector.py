"""
Ciel — Scheduler Connector (Phase 8)

Background execution is still execution.
Invisible daemon mutation is forbidden. Every scheduled task must be visible.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)


class SchedulerConnector:
    """Constitutional task scheduling.

    Every scheduled task must be visible. No invisible daemon mutation.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.SCHEDULER:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.SCHEDULER,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.SCHEDULE_TASK:
            return _schedule(request)

        if request.action == ConnectorAction.CANCEL_TASK:
            return ConnectorExecutionResult(
                executed=True, connector_type=ConnectorType.SCHEDULER,
                action=ConnectorAction.CANCEL_TASK, success=True,
                post_state={"cancelled": request.target},
                rationale=f"Task '{request.target}' cancelled.",
            )

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.SCHEDULER,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized scheduler action.",
        )


def _schedule(request: ConnectorRequest) -> ConnectorExecutionResult:
    schedule = request.params.get("schedule", "")
    visible = request.params.get("visible", True)

    if not visible:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.SCHEDULER,
            action=ConnectorAction.SCHEDULE_TASK, success=False,
            error="Invisible task scheduling is forbidden.",
            rationale="LAW: Every scheduled task must be visible. No invisible daemon mutation.",
        )

    if not schedule:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.SCHEDULER,
            action=ConnectorAction.SCHEDULE_TASK, success=False,
            error="No schedule provided.",
            rationale="Task must declare execution schedule.",
        )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.SCHEDULER,
        action=ConnectorAction.SCHEDULE_TASK, success=True,
        post_state={"scheduled": request.target, "schedule": schedule, "visible": True},
        rollback_reference=f"cancel_{request.target}",
        rationale=f"Task '{request.target}' scheduled: {schedule}. Visible.",
    )
