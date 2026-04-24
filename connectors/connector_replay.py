"""
Ciel — Connector Replay (Phase 8)

LAW-06: External mutation requires replay.
Every mutation must be reconstructable: who, why, what, how to rollback.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorClassification,
    ConnectorReplayRecord,
    ConnectorRequest,
)


class ConnectorReplay:
    """Replay capture for connector execution.

    LAW-06: If reality changed, it must be replayable.
    No invisible mutation. Ever.
    """

    @staticmethod
    def capture(
        request: ConnectorRequest,
        classification: ConnectorClassification,
        pre_state: dict | None = None,
        post_state: dict | None = None,
        command_issued: str = "",
        external_side_effects: tuple[str, ...] = (),
    ) -> ConnectorReplayRecord:
        """Capture replay data for a connector execution."""
        return ConnectorReplayRecord(
            request=request,
            classification=classification,
            pre_state=pre_state or {},
            post_state=post_state or {},
            command_issued=command_issued,
            external_side_effects=external_side_effects,
            rationale=(
                f"Replay captured for {classification.action.value} "
                f"on {classification.connector_type.value}. "
                f"Command: '{command_issued}'. "
                f"Side effects: {len(external_side_effects)}."
            ),
        )

    @staticmethod
    def is_required(classification: ConnectorClassification) -> bool:
        """Determine if replay capture is required."""
        return classification.requires_replay_capture

    @staticmethod
    def validate_completeness(record: ConnectorReplayRecord) -> tuple[bool, list[str]]:
        """Validate replay record is complete."""
        missing: list[str] = []
        if record.request is None:
            missing.append("request")
        if record.classification is None:
            missing.append("classification")
        if not record.rationale:
            missing.append("rationale")
        if record.classification and record.classification.requires_replay_capture:
            if not record.command_issued and not record.post_state:
                missing.append("command_issued or post_state (mutation without trace)")
        return len(missing) == 0, missing
