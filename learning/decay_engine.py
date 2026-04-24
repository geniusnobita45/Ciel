"""
Ciel — Decay Engine (Phase 6)

Confidence aging and relevance decay.
Fresh execution > old memory. Always.
Bounded [0.0, 1.0]. No exceptions.
"""

from __future__ import annotations

from learning.learning_models import DecayAssessment

# Constants
DAILY_DECAY_RATE: float = 0.005
DECAY_FLOOR: float = 0.10
STALE_THRESHOLD_DAYS: float = 7.0
SUPERSEDED_CONFIDENCE: float = 0.01


class DecayEngine:
    """Confidence aging and relevance decay.

    Pure. Deterministic. Bounded [0.0, 1.0].
    """

    @staticmethod
    def compute_decay(
        memory_id: str,
        original_confidence: float,
        age_days: float,
        is_superseded: bool = False,
    ) -> DecayAssessment:
        """Compute confidence decay for a memory record.

        Parameters:
            memory_id: Record identifier.
            original_confidence: Current stored confidence.
            age_days: Days since execution.
            is_superseded: Whether the record has been superseded.

        Returns:
            DecayAssessment — frozen, bounded, deterministic.
        """
        # Superseded collapse dominates
        if is_superseded:
            return DecayAssessment(
                memory_id=memory_id,
                original_confidence=original_confidence,
                decayed_confidence=SUPERSEDED_CONFIDENCE,
                age_days=age_days,
                is_stale=True,
                rationale=(
                    f"Superseded record collapsed to {SUPERSEDED_CONFIDENCE}. "
                    f"Nearly irrelevant, never deleted."
                ),
            )

        # Time-based decay
        decay_amount = age_days * DAILY_DECAY_RATE
        decayed = original_confidence - decay_amount

        # Floor enforcement
        decayed = max(DECAY_FLOOR, min(1.0, decayed))

        is_stale = age_days > STALE_THRESHOLD_DAYS

        return DecayAssessment(
            memory_id=memory_id,
            original_confidence=original_confidence,
            decayed_confidence=round(decayed, 6),
            age_days=age_days,
            is_stale=is_stale,
            rationale=(
                f"Decayed {decay_amount:.4f} over {age_days:.1f} days. "
                f"{'Stale. ' if is_stale else ''}"
                f"{'Floor applied.' if decayed == DECAY_FLOOR and original_confidence - decay_amount < DECAY_FLOOR else ''}"
            ),
        )

    @staticmethod
    def batch_decay(
        records: list[dict],
    ) -> list[DecayAssessment]:
        """Compute decay for multiple records."""
        return [
            DecayEngine.compute_decay(
                memory_id=r.get("memory_id", ""),
                original_confidence=r.get("confidence", 0.5),
                age_days=r.get("memory_age_days", 0.0),
                is_superseded=r.get("is_superseded", False),
            )
            for r in records
        ]
