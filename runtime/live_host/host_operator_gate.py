"""
Ciel — Host Operator Gate (Live Host Integration)

Enforce approval for ALL dangerous host actions.
No god mode. Full forensic logging.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from runtime.audit.immutable_chain import ImmutableChain
from runtime.persistence.persistent_state import PersistentState


class HostAction:
    DELETE_FOLDER = "DELETE_FOLDER"
    ORGANIZE_DOWNLOADS = "ORGANIZE_DOWNLOADS"
    PROCESS_KILL = "PROCESS_KILL"
    TEMP_CLEANUP = "TEMP_CLEANUP"
    STARTUP_MODIFY = "STARTUP_MODIFY"
    REGISTRY_MODIFY = "REGISTRY_MODIFY"
    FIREWALL_MODIFY = "FIREWALL_MODIFY"
    SOFTWARE_UNINSTALL = "SOFTWARE_UNINSTALL"
    BROWSER_DATA_ACCESS = "BROWSER_DATA_ACCESS"
    CREDENTIAL_ACCESS = "CREDENTIAL_ACCESS"


REQUIRES_APPROVAL = frozenset({
    HostAction.DELETE_FOLDER,
    HostAction.ORGANIZE_DOWNLOADS,
    HostAction.PROCESS_KILL,
    HostAction.TEMP_CLEANUP,
    HostAction.STARTUP_MODIFY,
    HostAction.REGISTRY_MODIFY,
    HostAction.FIREWALL_MODIFY,
    HostAction.SOFTWARE_UNINSTALL,
    HostAction.BROWSER_DATA_ACCESS,
    HostAction.CREDENTIAL_ACCESS,
})

# Actions that are ABSOLUTELY FORBIDDEN regardless of approval
FORBIDDEN_ACTIONS = frozenset({
    HostAction.REGISTRY_MODIFY,
    HostAction.FIREWALL_MODIFY,
    HostAction.SOFTWARE_UNINSTALL,
    HostAction.BROWSER_DATA_ACCESS,
    HostAction.CREDENTIAL_ACCESS,
})


@dataclass(frozen=True)
class GateDecision:
    allowed: bool
    action: str
    target: str
    gate_id: str
    operator: str
    reason: str
    rationale: str


class HostOperatorGate:
    """Operator gate for dangerous host actions."""

    _decisions: list[GateDecision] = []

    @classmethod
    def request(cls, action: str, target: str,
                operator: str = "", reason: str = "") -> GateDecision:
        """Request approval for a host action."""
        gid = f"gate-{uuid.uuid4().hex[:10]}"

        # FORBIDDEN — no override possible
        if action in FORBIDDEN_ACTIONS:
            decision = GateDecision(
                allowed=False, action=action, target=target,
                gate_id=gid, operator=operator, reason=reason,
                rationale=f"FORBIDDEN: {action} is constitutionally prohibited. "
                           f"No override available.",
            )
            cls._decisions.append(decision)
            ImmutableChain.append("HOST_GATE", "FORBIDDEN", f"{action}:{target}",
                                   False, False, decision.rationale)
            return decision

        # Requires approval
        if action in REQUIRES_APPROVAL:
            if not operator:
                decision = GateDecision(
                    allowed=False, action=action, target=target,
                    gate_id=gid, operator="", reason=reason,
                    rationale=f"BLOCKED: {action} requires operator identity.",
                )
                cls._decisions.append(decision)
                return decision

            if not reason:
                decision = GateDecision(
                    allowed=False, action=action, target=target,
                    gate_id=gid, operator=operator, reason="",
                    rationale=f"BLOCKED: {action} requires reason.",
                )
                cls._decisions.append(decision)
                return decision

            decision = GateDecision(
                allowed=True, action=action, target=target,
                gate_id=gid, operator=operator, reason=reason,
                rationale=f"APPROVED: {action} on '{target}' by '{operator}'. "
                           f"Reason: {reason}",
            )
            cls._decisions.append(decision)
            ImmutableChain.append("HOST_GATE", "APPROVED", f"{action}:{target}",
                                   True, True,
                                   f"Operator={operator}, Reason={reason}")
            PersistentState.record_audit(
                "HOST_GATE", action, target, True, True, "PRODUCTION",
                f"Operator={operator}, Gate={gid}")
            return decision

        # Non-dangerous: auto-approve
        decision = GateDecision(
            allowed=True, action=action, target=target,
            gate_id=gid, operator=operator or "auto", reason=reason or "safe_action",
            rationale=f"AUTO-APPROVED: {action} is not dangerous.",
        )
        cls._decisions.append(decision)
        return decision

    @classmethod
    def get_history(cls) -> list[GateDecision]:
        return list(cls._decisions)

    @classmethod
    def clear(cls):
        cls._decisions.clear()
