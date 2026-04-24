"""
Ciel — Production Audit (Phase 10)

Every production action permanently auditable. Missing fields = constitutional violation.
"""

from __future__ import annotations

from runtime.runtime_models import (
    DriftEvent, ProductionAuditRecord, RuntimeExecution, RuntimeMode,
)


class ProductionAudit:
    """Permanent audit for production runtime execution."""

    @staticmethod
    def record(
        execution: RuntimeExecution,
        snapshot_reference: str | None = None,
        vault_reference: str | None = None,
        model_route: str | None = None,
        drift_events: tuple[DriftEvent, ...] = (),
    ) -> ProductionAuditRecord:
        return ProductionAuditRecord(
            action=execution.action, connector=execution.connector_type,
            mode=execution.mode, executed=execution.executed, success=execution.success,
            snapshot_reference=snapshot_reference, vault_reference=vault_reference,
            model_route=model_route, drift_events=drift_events,
            rationale=(
                f"Audit: {execution.connector_type}/{execution.action} → "
                f"{'EXECUTED' if execution.executed else 'NOT EXECUTED'} "
                f"({'success' if execution.success else 'failed'}). "
                f"Mode: {execution.mode.value}."
            ),
        )

    @staticmethod
    def validate_completeness(audit: ProductionAuditRecord) -> tuple[bool, list[str]]:
        """Validate audit record completeness."""
        missing: list[str] = []
        if not audit.action:
            missing.append("action")
        if not audit.connector:
            missing.append("connector")
        if not audit.rationale:
            missing.append("rationale")
        if audit.mode == RuntimeMode.SIMULATION and audit.executed:
            missing.append("simulation_but_executed (contradiction)")
        return len(missing) == 0, missing

    @staticmethod
    def verify_no_simulation_leak(audit: ProductionAuditRecord) -> tuple[bool, str]:
        """Verify production audit doesn't contain undeclared simulation."""
        if audit.mode == RuntimeMode.PRODUCTION and not audit.executed:
            return True, "Production non-execution is valid (blocked/refused)."
        if audit.mode == RuntimeMode.SIMULATION and audit.executed:
            return False, "VIOLATION: Simulation mode but execution claimed. LAW-01."
        return True, "Audit mode consistent."
