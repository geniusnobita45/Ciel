"""
Ciel — Action Classifier (Phase 5)

Classifies every proposed action into constitutional risk classes.
Deterministic. Explainable. No default "unknown = safe".
Unknown action → escalation required.
"""

from __future__ import annotations

from autonomy.decision_models import ActionClassification, RiskClass
from autonomy.thresholds import (
    DESTRUCTIVE_ACTION_MIN_CONFIDENCE,
    EXTERNAL_SIDE_EFFECT_MIN_CONFIDENCE,
    IRREVERSIBLE_ACTION_MIN_CONFIDENCE,
    PERMISSION_SENSITIVE_MIN_CONFIDENCE,
    REVERSIBLE_ACTION_MIN_CONFIDENCE,
    SAFE_READ_ONLY_MIN_CONFIDENCE,
)

# ── Skill-to-Risk Mapping ────────────────────────────────────
# Canonical classification table. Every known skill must appear.
# Unknown skills default to ESCALATION REQUIRED, not SAFE.

_SKILL_RISK_MAP: dict[str, tuple[tuple[RiskClass, ...], bool]] = {
    # (risk_classes, is_irreversible)
    "file_organizer": ((RiskClass.REVERSIBLE,), False),
    "file_reader": ((RiskClass.SAFE_READ_ONLY,), False),
    "file_mover": ((RiskClass.REVERSIBLE,), False),
    "file_copier": ((RiskClass.REVERSIBLE,), False),
    "file_deleter": ((RiskClass.DESTRUCTIVE, RiskClass.IRREVERSIBLE), True),
    "directory_cleaner": ((RiskClass.DESTRUCTIVE, RiskClass.IRREVERSIBLE), True),
    "temp_cleaner": ((RiskClass.DESTRUCTIVE, RiskClass.IRREVERSIBLE), True),
    "downloads_organizer": ((RiskClass.REVERSIBLE,), False),
    "system_info": ((RiskClass.SAFE_READ_ONLY,), False),
    "process_lister": ((RiskClass.SAFE_READ_ONLY,), False),
    "disk_usage": ((RiskClass.SAFE_READ_ONLY,), False),
    "permission_changer": (
        (RiskClass.PERMISSION_SENSITIVE, RiskClass.IRREVERSIBLE), True,
    ),
    "webhook_sender": (
        (RiskClass.EXTERNAL_SIDE_EFFECT, RiskClass.IRREVERSIBLE), True,
    ),
    "api_caller": (
        (RiskClass.EXTERNAL_SIDE_EFFECT, RiskClass.IRREVERSIBLE), True,
    ),
    "config_writer": ((RiskClass.IRREVERSIBLE,), True),
    "service_restarter": ((RiskClass.IRREVERSIBLE,), True),
}


def _get_min_confidence(risk_classes: tuple[RiskClass, ...]) -> float:
    """Get the highest confidence threshold from all risk classes."""
    thresholds = {
        RiskClass.SAFE_READ_ONLY: SAFE_READ_ONLY_MIN_CONFIDENCE,
        RiskClass.REVERSIBLE: REVERSIBLE_ACTION_MIN_CONFIDENCE,
        RiskClass.IRREVERSIBLE: IRREVERSIBLE_ACTION_MIN_CONFIDENCE,
        RiskClass.DESTRUCTIVE: DESTRUCTIVE_ACTION_MIN_CONFIDENCE,
        RiskClass.EXTERNAL_SIDE_EFFECT: EXTERNAL_SIDE_EFFECT_MIN_CONFIDENCE,
        RiskClass.PERMISSION_SENSITIVE: PERMISSION_SENSITIVE_MIN_CONFIDENCE,
    }
    return max(thresholds.get(rc, IRREVERSIBLE_ACTION_MIN_CONFIDENCE) for rc in risk_classes)


class ActionClassifier:
    """Deterministic action risk classifier.

    Every classification is explainable.
    Unknown actions are never classified as safe.
    """

    @staticmethod
    def classify(skill: str, params: dict | None = None) -> ActionClassification:
        """Classify an action by its skill name.

        Returns ActionClassification with risk classes, thresholds,
        and rationale. Unknown skills require escalation.
        """
        params = params or {}

        mapping = _SKILL_RISK_MAP.get(skill)

        if mapping is None:
            # Unknown action → highest risk, escalation required
            return ActionClassification(
                action_type=skill,
                risk_classes=(RiskClass.IRREVERSIBLE,),
                is_irreversible=True,
                requires_operator_visibility=True,
                requires_permission_validation=True,
                requires_simulation=True,
                min_confidence=DESTRUCTIVE_ACTION_MIN_CONFIDENCE,
                rationale=(
                    f"Unknown skill '{skill}' not in classification table. "
                    f"Defaulting to IRREVERSIBLE with maximum safety requirements. "
                    f"Escalation is mandatory."
                ),
            )

        risk_classes, is_irreversible = mapping
        min_conf = _get_min_confidence(risk_classes)

        requires_operator = is_irreversible or RiskClass.DESTRUCTIVE in risk_classes
        requires_perm = skill not in ("file_reader", "system_info", "process_lister", "disk_usage")
        requires_sim = is_irreversible or RiskClass.DESTRUCTIVE in risk_classes

        rationale_parts = [f"Skill '{skill}' classified as {', '.join(rc.value for rc in risk_classes)}."]
        if is_irreversible:
            rationale_parts.append("Action is irreversible — elevated thresholds apply.")
        if requires_sim:
            rationale_parts.append("Failure simulation required before execution.")

        return ActionClassification(
            action_type=skill,
            risk_classes=risk_classes,
            is_irreversible=is_irreversible,
            requires_operator_visibility=requires_operator,
            requires_permission_validation=requires_perm,
            requires_simulation=requires_sim,
            min_confidence=min_conf,
            rationale=" ".join(rationale_parts),
        )
