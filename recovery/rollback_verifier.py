"""
Ciel — Rollback Verifier (Phase 7)

LAW-01: Rollback must be verified before use.
Unverified rollback = no rollback. Never assume rollback works. Proof required.
"""

from __future__ import annotations

from recovery.recovery_models import (
    FailureEvent,
    RollbackAssessment,
    RollbackStatus,
)


class RollbackVerifier:
    """Verifies rollback viability. Never trusts declared rollback.

    Only verified rollback matters.
    UNVERIFIED = treat as no rollback.
    PARTIAL_ONLY = requires escalation.
    IMPOSSIBLE = requires refusal.
    """

    @staticmethod
    def verify(
        event: FailureEvent,
        checkpoint_exists: bool = False,
        checkpoint_valid: bool = False,
        restoration_tested: bool = False,
        dependencies_available: bool = True,
        irreversible_actions_taken: tuple[str, ...] = (),
    ) -> RollbackAssessment:
        """Verify rollback viability for a failure event.

        Returns RollbackAssessment — never assumes rollback works.
        """
        # No checkpoint = impossible
        if not checkpoint_exists:
            return RollbackAssessment(
                status=RollbackStatus.IMPOSSIBLE,
                checkpoint_valid=False,
                restoration_viable=False,
                rollback_atomic=False,
                dependencies_consistent=dependencies_available,
                rationale="No checkpoint exists. Rollback impossible.",
                constitutional_basis="EXECUTION_DOCTRINE §4 CP-01: No irreversible action without checkpoint.",
            )

        # Checkpoint exists but invalid
        if not checkpoint_valid:
            return RollbackAssessment(
                status=RollbackStatus.UNVERIFIED,
                checkpoint_valid=False,
                restoration_viable=False,
                rollback_atomic=False,
                dependencies_consistent=dependencies_available,
                rationale=(
                    "Checkpoint exists but failed validation. "
                    "Treating as no rollback. UNVERIFIED = absent."
                ),
                constitutional_basis="EXECUTION_DOCTRINE §4 CP-02: Checkpoint must be validatable.",
            )

        # Checkpoint valid but restoration not tested
        if not restoration_tested:
            return RollbackAssessment(
                status=RollbackStatus.UNVERIFIED,
                checkpoint_valid=True,
                restoration_viable=False,
                rollback_atomic=False,
                dependencies_consistent=dependencies_available,
                rationale=(
                    "Checkpoint valid but restoration never tested. "
                    "Treating as UNVERIFIED. Proof required."
                ),
                constitutional_basis="EXECUTION_DOCTRINE §5 RB-02: Rollback must be validated.",
            )

        # Some irreversible actions already taken = partial only
        if irreversible_actions_taken:
            return RollbackAssessment(
                status=RollbackStatus.PARTIAL_ONLY,
                checkpoint_valid=True,
                restoration_viable=True,
                rollback_atomic=False,
                dependencies_consistent=dependencies_available,
                irreversible_subset=irreversible_actions_taken,
                blast_radius=len(irreversible_actions_taken),
                rationale=(
                    f"Checkpoint valid and restoration tested, but "
                    f"{len(irreversible_actions_taken)} irreversible action(s) "
                    f"cannot be rolled back: {', '.join(irreversible_actions_taken)}. "
                    f"Partial rollback only. Escalation required."
                ),
                constitutional_basis="EXECUTION_DOCTRINE §5 RB-03: Partial rollback is corruption unless explicitly modeled.",
            )

        # Dependencies unavailable
        if not dependencies_available:
            return RollbackAssessment(
                status=RollbackStatus.UNVERIFIED,
                checkpoint_valid=True,
                restoration_viable=False,
                rollback_atomic=False,
                dependencies_consistent=False,
                rationale="Dependencies unavailable. Rollback cannot guarantee consistency.",
                constitutional_basis="EXECUTION_DOCTRINE §7 RSM-04: Dependency verification required.",
            )

        # Full verified rollback
        return RollbackAssessment(
            status=RollbackStatus.VERIFIED_SAFE,
            checkpoint_valid=True,
            restoration_viable=True,
            rollback_atomic=True,
            dependencies_consistent=True,
            rationale="Rollback fully verified: checkpoint valid, restoration tested, dependencies consistent.",
            constitutional_basis="EXECUTION_DOCTRINE §5: Rollback verified and safe.",
        )
