"""
Ciel — Connector Checkpoint (Phase 8)

Checkpoint management for connector execution.
No irreversible action without checkpoint (EXECUTION_DOCTRINE §4 CP-01).
"""

from __future__ import annotations

import uuid

from connectors.connector_models import (
    ConnectorCheckpoint,
    ConnectorClassification,
    ConnectorRequest,
    ConnectorRiskLevel,
    ConnectorType,
)


class ConnectorCheckpointManager:
    """Manages checkpoints for connector execution.

    CP-01: No irreversible action without checkpoint.
    CP-02: Checkpoint must be validatable.
    CP-05: Checkpoint failure = execution halt.
    """

    @staticmethod
    def create(
        request: ConnectorRequest,
        classification: ConnectorClassification,
        pre_state: dict | None = None,
    ) -> ConnectorCheckpoint:
        """Create a checkpoint before connector execution."""
        checkpoint_id = f"cp-{uuid.uuid4().hex[:12]}"

        return ConnectorCheckpoint(
            checkpoint_id=checkpoint_id,
            connector_type=request.connector_type,
            pre_state=pre_state or {},
            valid=True,
            restorable=bool(pre_state),
            rationale=(
                f"Checkpoint created for {classification.action.value} "
                f"on {classification.connector_type.value}. "
                f"{'Restorable with pre-state.' if pre_state else 'No pre-state captured — limited restoration.'}"
            ),
        )

    @staticmethod
    def validate(checkpoint: ConnectorCheckpoint) -> tuple[bool, str]:
        """Validate a checkpoint is usable for rollback."""
        if not checkpoint.valid:
            return False, "Checkpoint marked invalid."
        if not checkpoint.checkpoint_id:
            return False, "Checkpoint has no ID."
        if not checkpoint.restorable:
            return False, "Checkpoint is not restorable (no pre-state)."
        return True, "Checkpoint valid and restorable."

    @staticmethod
    def is_required(classification: ConnectorClassification) -> bool:
        """Determine if a checkpoint is required for this action."""
        return classification.requires_checkpoint
