"""
Ciel — Failure Classifier (Phase 7)

Classifies failures into constitutional recovery categories.
Deterministic. Unknown defaults upward in severity. Never downward.
"""

from __future__ import annotations

from recovery.recovery_models import (
    FailureClassification,
    FailureEvent,
    FailureType,
)

# Error patterns → failure type mapping
_TRANSIENT_PATTERNS: frozenset[str] = frozenset({
    "timeout", "connection_reset", "temporary", "rate_limit",
    "service_unavailable", "retry_after",
})

_PERMISSION_PATTERNS: frozenset[str] = frozenset({
    "permission_denied", "access_denied", "unauthorized", "forbidden",
    "insufficient_privileges",
})

_DEPENDENCY_PATTERNS: frozenset[str] = frozenset({
    "dependency_unavailable", "service_down", "endpoint_unreachable",
    "dns_resolution_failed", "connection_refused",
})


class FailureClassifier:
    """Deterministic failure classification.

    Unknown failures default to higher severity.
    Never lower. Unknown = dangerous.
    """

    @staticmethod
    def analyze(event: FailureEvent) -> FailureClassification:
        """Classify a failure event.

        Returns FailureClassification with severity, recoverability,
        and constitutional rationale.
        """
        error_lower = event.error_type.lower()
        msg_lower = event.error_message.lower()
        combined = f"{error_lower} {msg_lower}"

        # Constitutional failure — highest priority check
        if "constitutional" in combined or "invariant" in combined:
            return FailureClassification(
                failure_type=FailureType.CONSTITUTIONAL,
                severity="SUPREME",
                is_recoverable=False,
                retry_eligible=False,
                requires_escalation=True,
                rationale="Constitutional violation detected. Recovery forbidden without operator review.",
                evidence={"error_type": event.error_type, "message": event.error_message},
            )

        # Irreversible damage
        if event.is_irreversible_step and event.has_external_side_effect:
            return FailureClassification(
                failure_type=FailureType.IRREVERSIBLE_DAMAGE,
                severity="CRITICAL",
                is_recoverable=False,
                retry_eligible=False,
                requires_escalation=True,
                rationale=(
                    "Irreversible step with external side effect failed. "
                    "Damage may be permanent. Escalation mandatory."
                ),
                evidence={"step": event.step_name, "index": event.step_index},
            )

        # Permission failure
        if any(p in combined for p in _PERMISSION_PATTERNS):
            return FailureClassification(
                failure_type=FailureType.PERMISSION,
                severity="HIGH",
                is_recoverable=False,
                retry_eligible=False,
                requires_escalation=True,
                rationale="Permission failure. Retry without new authorization is futile.",
                evidence={"error_type": event.error_type},
            )

        # State divergence
        if event.pre_state and event.post_state and event.pre_state != event.post_state:
            if event.is_irreversible_step:
                return FailureClassification(
                    failure_type=FailureType.STATE_DIVERGENCE,
                    severity="CRITICAL",
                    is_recoverable=False,
                    retry_eligible=False,
                    requires_escalation=True,
                    rationale=(
                        "State divergence on irreversible step. "
                        "Pre-state != post-state. Recovery requires verification."
                    ),
                    evidence={"pre": event.pre_state, "post": event.post_state},
                )
            return FailureClassification(
                failure_type=FailureType.STATE_DIVERGENCE,
                severity="HIGH",
                is_recoverable=True,
                retry_eligible=False,
                requires_escalation=True,
                rationale="State divergence detected. Rollback may be required.",
                evidence={"pre": event.pre_state, "post": event.post_state},
            )

        # Dependency failure
        if any(p in combined for p in _DEPENDENCY_PATTERNS):
            return FailureClassification(
                failure_type=FailureType.DEPENDENCY,
                severity="MEDIUM",
                is_recoverable=True,
                retry_eligible=True,
                requires_escalation=False,
                rationale="External dependency failure. Retry valid if dependency recovers.",
                evidence={"error_type": event.error_type},
            )

        # Transient failure
        if any(p in combined for p in _TRANSIENT_PATTERNS):
            return FailureClassification(
                failure_type=FailureType.TRANSIENT,
                severity="LOW",
                is_recoverable=True,
                retry_eligible=event.retry_count < 3,
                requires_escalation=event.retry_count >= 3,
                rationale=(
                    "Transient failure. Retry eligible if budget not exhausted."
                    if event.retry_count < 3
                    else "Transient failure but retry budget exhausted. Escalation required."
                ),
                evidence={"retries": event.retry_count},
            )

        # Contradiction failure
        if "contradiction" in combined or "contradicted" in combined:
            return FailureClassification(
                failure_type=FailureType.CONTRADICTION,
                severity="HIGH",
                is_recoverable=True,
                retry_eligible=False,
                requires_escalation=True,
                rationale="Contradictory evidence invalidates execution truth. Escalation mandatory.",
                evidence={"error_type": event.error_type},
            )

        # Unknown failure → defaults upward, never downward
        return FailureClassification(
            failure_type=FailureType.STATE_DIVERGENCE,
            severity="HIGH",
            is_recoverable=False,
            retry_eligible=False,
            requires_escalation=True,
            rationale=(
                f"Unknown failure type '{event.error_type}'. "
                f"Defaulting to HIGH severity. Unknown = dangerous."
            ),
            evidence={"error_type": event.error_type, "message": event.error_message},
        )
