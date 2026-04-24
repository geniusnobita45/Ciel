"""
Ciel — Connector Gate (Phase 8)

Supreme enforcement layer for connector execution.
9-check verification chain. Same constitutional severity as RecoveryGate.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorClassification,
    ConnectorGateDecision,
    ConnectorPermission,
    ConnectorRequest,
    ConnectorRiskLevel,
    ConnectorVerdict,
)
from connectors.connector_router import ConnectorRouter
from connectors.connector_permissions import ConnectorPermissions
from connectors.connector_checkpoint import ConnectorCheckpointManager
from connectors.connector_sandbox import ConnectorSandbox


class ConnectorGate:
    """9-check constitutional verification chain for connectors.

    1. Connector eligibility
    2. Permission scope validation
    3. Destructive action classification
    4. Checkpoint verification
    5. Rollback declaration
    6. Recovery path validation
    7. Replay capture readiness
    8. Credential safety verification
    9. Constitutional final check
    """

    @staticmethod
    def enforce(
        request: ConnectorRequest,
        available_scopes: frozenset[str] | None = None,
        operator_approved: bool = False,
        checkpoint_exists: bool = False,
        rollback_declared: bool = False,
        recovery_path_clear: bool = True,
        replay_ready: bool = False,
        credential_safe: bool = True,
    ) -> ConnectorGateDecision:
        """Run the full 9-check verification chain."""
        triggers: list[str] = []

        # 1. Classify
        classification = ConnectorRouter.classify(request)

        # 2. Permission
        permission = ConnectorPermissions.validate(
            classification, available_scopes, operator_approved,
        )
        if not permission.granted:
            triggers.append(f"permission_denied: {permission.denied_reason}")

        # 3. Destructive classification
        is_destructive = classification.risk_level in (
            ConnectorRiskLevel.DESTRUCTIVE,
            ConnectorRiskLevel.EXTERNAL_MUTATION,
            ConnectorRiskLevel.CREDENTIAL_ACCESS,
        )

        # 4. Checkpoint verification
        cp_valid = True
        if classification.requires_checkpoint and not checkpoint_exists:
            triggers.append("checkpoint_required_but_missing")
            cp_valid = False

        # 5. Rollback declaration
        rb_declared = rollback_declared
        if classification.requires_rollback_declaration and not rollback_declared:
            triggers.append("rollback_declaration_missing")
            rb_declared = False

        # 6. Recovery path
        if is_destructive and not recovery_path_clear:
            triggers.append("recovery_path_unclear_for_destructive")

        # 7. Replay readiness
        rp_ready = replay_ready
        if classification.requires_replay_capture and not replay_ready:
            triggers.append("replay_capture_not_ready")
            rp_ready = False

        # 8. Credential safety
        cred_safe = credential_safe
        if classification.risk_level == ConnectorRiskLevel.CREDENTIAL_ACCESS and not credential_safe:
            triggers.append("credential_safety_violation")
            cred_safe = False

        # 9. Sandbox verification
        sandbox = ConnectorSandbox.verify(request, classification)
        sandbox_ok = sandbox.verified
        if not sandbox_ok:
            triggers.append(f"sandbox_violation: {sandbox.rationale}")

        # Decision
        if not triggers:
            return ConnectorGateDecision(
                verdict=ConnectorVerdict.ALLOW,
                classification=classification,
                permission=permission,
                checkpoint_valid=cp_valid,
                rollback_declared=rb_declared,
                replay_ready=rp_ready,
                sandbox_verified=sandbox_ok,
                credential_safe=cred_safe,
                rationale="All 9 checks passed. Connector execution authorized.",
                constitutional_basis="Phase 8: Full verification chain passed.",
            )

        # Determine severity
        block_triggers = {"credential_safety_violation", "sandbox_violation"}
        refuse_triggers = {"permission_denied", "checkpoint_required_but_missing", "rollback_declaration_missing"}

        has_block = any(any(bt in t for bt in block_triggers) for t in triggers)
        has_refuse = any(any(rt in t for rt in refuse_triggers) for t in triggers)

        if has_block:
            verdict = ConnectorVerdict.BLOCK
        elif has_refuse:
            verdict = ConnectorVerdict.REFUSE
        else:
            verdict = ConnectorVerdict.ESCALATE

        return ConnectorGateDecision(
            verdict=verdict,
            classification=classification,
            permission=permission if permission else None,
            checkpoint_valid=cp_valid,
            rollback_declared=rb_declared,
            replay_ready=rp_ready,
            sandbox_verified=sandbox_ok,
            credential_safe=cred_safe,
            triggers=tuple(triggers),
            rationale=(
                f"Connector {verdict.value}. {len(triggers)} trigger(s): "
                f"{'; '.join(triggers)}"
            ),
            constitutional_basis="Phase 8 LAW-01: No connector bypass permitted.",
        )
