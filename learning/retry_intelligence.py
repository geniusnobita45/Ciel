"""
Ciel — Retry Intelligence (Phase 6)

"Retrying the same unknown is not intelligence."
AUTONOMY_DOCTRINE §6.
"""

from __future__ import annotations

from typing import Any

from learning.learning_models import RetryAssessment, RetryClassification

MAX_CONSECUTIVE_SAME_FAILURE: int = 2
MIN_RETRIES_FOR_LOOP: int = 3


class RetryIntelligence:
    """Intelligent retry assessment.

    Detects useless retries, loops, and recommends escalation.
    """

    @staticmethod
    def assess(
        intent: str,
        history: list[dict[str, Any]],
        current_failure_reason: str | None = None,
    ) -> RetryAssessment:
        """Assess whether retrying is intelligent.

        Parameters:
            intent: The intent being retried.
            history: Past execution records for this intent.
            current_failure_reason: Reason for the current failure.

        Returns:
            RetryAssessment — frozen, deterministic.
        """
        if not history:
            return RetryAssessment(
                classification=RetryClassification.RETRY_WORTHY,
                is_loop=False,
                consecutive_failures=0,
                has_new_evidence=True,
                recommended_action="First attempt. Retry is valid.",
                rationale="No prior history. Retry permitted.",
            )

        # Count consecutive failures
        sorted_recs = sorted(history, key=lambda r: r.get("executed_at", ""), reverse=True)
        consecutive = 0
        for r in sorted_recs:
            if r.get("final_status") in ("failed", "timeout"):
                consecutive += 1
            else:
                break

        # Check for same failure reason repetition
        recent_reasons = [
            r.get("failure_reason", "") for r in sorted_recs[:5]
            if r.get("final_status") in ("failed", "timeout")
        ]
        same_reason_count = sum(
            1 for reason in recent_reasons
            if reason and reason == current_failure_reason
        )
        has_new_evidence = same_reason_count < MAX_CONSECUTIVE_SAME_FAILURE

        # Loop detection
        is_loop = (
            consecutive >= MIN_RETRIES_FOR_LOOP
            and not has_new_evidence
        )

        # Classification
        if is_loop:
            return RetryAssessment(
                classification=RetryClassification.ESCALATE_INSTEAD,
                is_loop=True,
                consecutive_failures=consecutive,
                has_new_evidence=False,
                recommended_action=(
                    f"ESCALATE. {consecutive} consecutive failures with same reason. "
                    f"Retrying the same unknown is not intelligence."
                ),
                rationale=(
                    f"Retry loop detected for '{intent}'. "
                    f"Same failure '{current_failure_reason}' repeated "
                    f"{same_reason_count} times without new evidence."
                ),
            )

        if consecutive >= MAX_CONSECUTIVE_SAME_FAILURE and not has_new_evidence:
            return RetryAssessment(
                classification=RetryClassification.NOT_RETRY_WORTHY,
                is_loop=False,
                consecutive_failures=consecutive,
                has_new_evidence=False,
                recommended_action=(
                    "Do not retry. Same failure without new evidence."
                ),
                rationale=(
                    f"Intent '{intent}' failed {consecutive} times consecutively. "
                    f"No new evidence to support retry."
                ),
            )

        return RetryAssessment(
            classification=RetryClassification.RETRY_WORTHY,
            is_loop=False,
            consecutive_failures=consecutive,
            has_new_evidence=has_new_evidence,
            recommended_action="Retry permitted. New evidence or different failure mode.",
            rationale=f"Intent '{intent}': {consecutive} consecutive failures, new evidence available.",
        )
