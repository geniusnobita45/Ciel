"""
Ciel — Connector Audit (Phase 8)

Stronger than execution audit. Because execution touched reality.
Missing audit fields = constitutional violation, not warning.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAuditRecord,
    ConnectorClassification,
    ConnectorExecutionResult,
    ConnectorGateDecision,
    ConnectorRequest,
)


class ConnectorAudit:
    """Permanent audit system for connector execution.

    Must capture: connector, pre/post state, permission, checkpoint,
    rollback, actor, command, result, side effects, recovery linkage, replay.
    """

    @staticmethod
    def record(
        request: ConnectorRequest,
        classification: ConnectorClassification,
        gate_decision: ConnectorGateDecision,
        execution_result: ConnectorExecutionResult | None = None,
        replay_data: dict | None = None,
        checkpoint_reference: str | None = None,
        rollback_reference: str | None = None,
        recovery_linkage: str | None = None,
    ) -> ConnectorAuditRecord:
        """Create a permanent audit record for connector execution."""
        executed = execution_result is not None and execution_result.executed

        return ConnectorAuditRecord(
            request=request,
            classification=classification,
            gate_decision=gate_decision,
            execution_result=execution_result,
            replay_data=replay_data or {},
            checkpoint_reference=checkpoint_reference,
            rollback_reference=rollback_reference,
            recovery_linkage=recovery_linkage,
            rationale=(
                f"Audit: {classification.connector_type.value}/"
                f"{classification.action.value} → "
                f"{gate_decision.verdict.value}"
                f"{' → EXECUTED' if executed else ' → NOT EXECUTED'}"
            ),
        )

    @staticmethod
    def validate_completeness(audit: ConnectorAuditRecord) -> tuple[bool, list[str]]:
        """Validate audit record completeness.

        Missing fields = constitutional violation.
        """
        missing: list[str] = []

        if audit.request is None:
            missing.append("request")
        if audit.classification is None:
            missing.append("classification")
        if audit.gate_decision is None:
            missing.append("gate_decision")
        if not audit.rationale:
            missing.append("rationale")

        # If executed, must have execution_result
        if (audit.gate_decision and audit.gate_decision.verdict.value == "ALLOW"
                and audit.execution_result is None):
            missing.append("execution_result (ALLOW verdict but no result)")

        # If destructive, must have checkpoint
        if (audit.classification and audit.classification.requires_checkpoint
                and audit.checkpoint_reference is None
                and audit.execution_result and audit.execution_result.executed):
            missing.append("checkpoint_reference (destructive action without checkpoint)")

        return len(missing) == 0, missing
