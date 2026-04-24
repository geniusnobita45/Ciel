"""
Ciel — Constitutional Exception Hierarchy (Phase 4.10)

Structured exceptions for constitutional violations.
Every exception carries invariant_id, severity, and context.
No generic exceptions allowed.
"""

from __future__ import annotations

from typing import Any


class ConstitutionalViolation(Exception):
    """Base exception for all constitutional violations.

    Every violation is traceable to a specific invariant.
    """

    def __init__(
        self,
        invariant_id: str,
        message: str,
        severity: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        self.invariant_id = invariant_id
        self.severity = severity
        self.context = context or {}
        super().__init__(
            f"[{severity}] {invariant_id}: {message}"
        )


class CriticalViolation(ConstitutionalViolation):
    """Maps to CF-xx and SUPREME severity invariants.

    Response: HALT + ESCALATE. No retry. No recovery.
    """

    def __init__(
        self,
        invariant_id: str,
        message: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(invariant_id, message, "SUPREME", context)


class HighSeverityViolation(ConstitutionalViolation):
    """HIGH severity violations. Require attention but not immediate halt."""

    def __init__(
        self,
        invariant_id: str,
        message: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(invariant_id, message, "HIGH", context)


class InvariantViolation(ConstitutionalViolation):
    """Violation of a non-negotiable invariant (INV-xx)."""

    def __init__(
        self,
        invariant_id: str,
        message: str,
        severity: str = "CRITICAL",
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(invariant_id, message, severity, context)


class ForbiddenBehaviorViolation(ConstitutionalViolation):
    """Violation of an explicitly forbidden behavior (FB-xx)."""

    def __init__(
        self,
        invariant_id: str,
        message: str,
        severity: str = "SUPREME",
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(invariant_id, message, severity, context)
