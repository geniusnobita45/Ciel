"""
Ciel — Runtime Constitutional Guard (Phase 4.10)

Deterministic. No IO. No async. No hidden state.
Validates → Raises → Escalates. Nothing else.
"""

from __future__ import annotations

from typing import Any

from architecture.enforcement import (
    ConstitutionalEnforcementRegistry,
    _VALID_SEVERITIES,
)
from architecture.exceptions import (
    ConstitutionalViolation,
    CriticalViolation,
    ForbiddenBehaviorViolation,
    HighSeverityViolation,
    InvariantViolation,
)

# Singleton registry — loaded once, immutable, no IO.
_REGISTRY = ConstitutionalEnforcementRegistry()

_SEVERITY_TO_EXCEPTION: dict[str, type[ConstitutionalViolation]] = {
    "SUPREME": CriticalViolation,
    "CRITICAL": InvariantViolation,
    "HIGH": HighSeverityViolation,
}


class ConstitutionalGuard:
    """Runtime enforcement of constitutional invariants.

    ZERO SIDE EFFECTS:
    - Does NOT write to DB
    - Does NOT modify memory
    - Does NOT retry operations
    - Does NOT auto-correct

    It only: validates, raises, escalates.
    """

    @staticmethod
    def validate_invariant(
        invariant_id: str,
        condition: bool,
        context: dict[str, Any] | None = None,
    ) -> None:
        """If condition is False, raise the appropriate violation.

        Pulls severity and failure description from the enforcement
        registry. No duplication of metadata.
        """
        if condition:
            return

        inv = _REGISTRY.get_by_invariant(invariant_id)

        if inv is not None:
            severity = inv.severity
            message = inv.failure_mode_if_broken
            law_type = inv.law_type
        else:
            severity = "CRITICAL"
            message = f"Invariant {invariant_id} violated (unmapped)."
            law_type = "invariant"

        ctx = context or {}
        ctx["invariant_id"] = invariant_id

        if law_type == "forbidden":
            raise ForbiddenBehaviorViolation(
                invariant_id, message, severity, ctx,
            )

        exc_cls = _SEVERITY_TO_EXCEPTION.get(severity, InvariantViolation)

        if exc_cls is CriticalViolation:
            raise exc_cls(invariant_id, message, ctx)
        elif exc_cls is HighSeverityViolation:
            raise exc_cls(invariant_id, message, ctx)
        else:
            raise exc_cls(invariant_id, message, severity, ctx)

    @staticmethod
    def enforce_bounds(
        value: float,
        min_val: float,
        max_val: float,
        invariant_id: str,
    ) -> float:
        """Enforce numeric bounds. Used for H2 confidence [0.0, 1.0].

        Returns the value if in bounds. Raises if out of bounds.
        """
        if value < min_val:
            raise CriticalViolation(
                invariant_id,
                f"Value {value} below minimum {min_val}.",
                {"value": value, "min": min_val, "max": max_val},
            )
        if value > max_val:
            raise CriticalViolation(
                invariant_id,
                f"Value {value} exceeds maximum {max_val}.",
                {"value": value, "min": min_val, "max": max_val},
            )
        return value

    @staticmethod
    def assert_no_fork(
        superseded_by: str | None,
        memory_id: str,
    ) -> None:
        """Assert a record has not already been superseded. [C4, INV-11]"""
        if superseded_by is not None:
            raise CriticalViolation(
                "CF-04",
                f"Record '{memory_id}' already superseded by "
                f"'{superseded_by}'. Fork not allowed.",
                {
                    "memory_id": memory_id,
                    "superseded_by": superseded_by,
                },
            )

    @staticmethod
    def assert_symmetric_markers(
        record_a_id: str,
        record_b_id: str,
        markers_a: list[str],
        markers_b: list[str],
    ) -> None:
        """Assert contradiction markers are symmetric. [H1, CF-07]"""
        a_has_b = record_b_id in markers_a
        b_has_a = record_a_id in markers_b

        if a_has_b != b_has_a:
            raise CriticalViolation(
                "CF-07",
                f"Asymmetric contradiction: A({record_a_id}) has B={a_has_b}, "
                f"B({record_b_id}) has A={b_has_a}.",
                {
                    "record_a": record_a_id,
                    "record_b": record_b_id,
                    "a_has_b": a_has_b,
                    "b_has_a": b_has_a,
                },
            )

    @staticmethod
    def halt_on_critical(violation: ConstitutionalViolation) -> None:
        """Section 4 response: HALT, LOG, ESCALATE, PRESERVE, NO RETRY.

        Re-raises the violation. Prevents continuation.
        """
        raise violation
