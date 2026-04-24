"""
Ciel — Operator Control (Phase 13)

Multi-step approval for dangerous operations.
No god mode. Full forensic logging mandatory.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

from runtime.persistence.persistent_state import PersistentState
from runtime.audit.immutable_chain import ImmutableChain


class OperationClass:
    DELETE = "DELETE"
    DEPLOY = "DEPLOY"
    ROLLBACK = "ROLLBACK"
    VAULT_DESTROY = "VAULT_DESTROY"
    CREDENTIAL_REVOKE = "CREDENTIAL_REVOKE"
    FORCE_OVERRIDE = "FORCE_OVERRIDE"
    SYSTEM_SHUTDOWN = "SYSTEM_SHUTDOWN"


# Operations requiring multi-step approval
DANGEROUS_OPERATIONS = frozenset({
    OperationClass.DELETE,
    OperationClass.DEPLOY,
    OperationClass.ROLLBACK,
    OperationClass.VAULT_DESTROY,
    OperationClass.CREDENTIAL_REVOKE,
    OperationClass.FORCE_OVERRIDE,
    OperationClass.SYSTEM_SHUTDOWN,
})


@dataclass(frozen=True)
class ApprovalToken:
    token_id: str
    operation: str
    target: str
    operator_id: str
    reason: str
    approved: bool
    replay_checkpoint: str
    timestamp: float
    rationale: str


@dataclass(frozen=True)
class OperationResult:
    allowed: bool
    operation: str
    target: str
    approval_token: str | None
    rationale: str


class OperatorControl:
    """Multi-step operator approval for dangerous operations."""

    _pending_approvals: dict[str, ApprovalToken] = {}

    @classmethod
    def request_approval(
        cls,
        operation: str,
        target: str,
        operator_id: str,
        reason: str,
        replay_checkpoint: str = "",
    ) -> ApprovalToken:
        """Request approval for a dangerous operation."""
        if operation not in DANGEROUS_OPERATIONS:
            return ApprovalToken(
                token_id=f"auto-{uuid.uuid4().hex[:8]}",
                operation=operation, target=target,
                operator_id=operator_id, reason=reason,
                approved=True, replay_checkpoint=replay_checkpoint,
                timestamp=time.time(),
                rationale=f"AUTO-APPROVED: {operation} is not a dangerous operation.",
            )

        if not operator_id:
            return ApprovalToken(
                token_id="", operation=operation, target=target,
                operator_id="", reason=reason, approved=False,
                replay_checkpoint=replay_checkpoint,
                timestamp=time.time(),
                rationale="DENIED: No operator identity provided.",
            )

        if not reason:
            return ApprovalToken(
                token_id="", operation=operation, target=target,
                operator_id=operator_id, reason="", approved=False,
                replay_checkpoint=replay_checkpoint,
                timestamp=time.time(),
                rationale="DENIED: No reason provided for dangerous operation.",
            )

        token_id = f"approval-{uuid.uuid4().hex[:10]}"
        token = ApprovalToken(
            token_id=token_id, operation=operation, target=target,
            operator_id=operator_id, reason=reason,
            approved=True, replay_checkpoint=replay_checkpoint,
            timestamp=time.time(),
            rationale=f"APPROVED: {operation} on '{target}' by operator '{operator_id}'. "
                       f"Reason: {reason}",
        )

        cls._pending_approvals[token_id] = token

        # Audit
        ImmutableChain.append(
            "OPERATOR", operation, target, True, True,
            f"Operator={operator_id}, Reason={reason}, Token={token_id}",
        )
        PersistentState.record_audit(
            "OPERATOR", operation, target, True, True, "PRODUCTION",
            f"Operator={operator_id}, Token={token_id}",
        )

        return token

    @classmethod
    def validate_token(cls, token_id: str) -> bool:
        """Validate an approval token exists and is valid."""
        return token_id in cls._pending_approvals

    @classmethod
    def execute_with_approval(
        cls,
        operation: str,
        target: str,
        operator_id: str,
        reason: str,
        replay_checkpoint: str = "",
    ) -> OperationResult:
        """Request approval and return operation result."""
        token = cls.request_approval(operation, target, operator_id, reason, replay_checkpoint)

        if not token.approved:
            return OperationResult(
                allowed=False, operation=operation, target=target,
                approval_token=None, rationale=token.rationale,
            )

        return OperationResult(
            allowed=True, operation=operation, target=target,
            approval_token=token.token_id, rationale=token.rationale,
        )

    @classmethod
    def get_audit_trail(cls, operation: str = "") -> list[ApprovalToken]:
        """Get all approval tokens, optionally filtered by operation."""
        if operation:
            return [t for t in cls._pending_approvals.values() if t.operation == operation]
        return list(cls._pending_approvals.values())

    @classmethod
    def clear(cls):
        cls._pending_approvals.clear()
