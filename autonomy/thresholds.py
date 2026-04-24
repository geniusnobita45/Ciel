"""
Ciel — Constitutional Thresholds (Phase 5)

Immutable, documented, testable confidence thresholds.
No magic numbers inside engines. All values defined here.
"""

from __future__ import annotations

# ── Confidence Thresholds by Risk Class ──────────────────────
# These values are constitutional. Changing them weakens safety.

SAFE_READ_ONLY_MIN_CONFIDENCE: float = 0.50
REVERSIBLE_ACTION_MIN_CONFIDENCE: float = 0.75
IRREVERSIBLE_ACTION_MIN_CONFIDENCE: float = 0.92
DESTRUCTIVE_ACTION_MIN_CONFIDENCE: float = 0.95
EXTERNAL_SIDE_EFFECT_MIN_CONFIDENCE: float = 0.90
PERMISSION_SENSITIVE_MIN_CONFIDENCE: float = 0.90

# ── Retry Budgets ────────────────────────────────────────────

DEFAULT_RETRY_BUDGET: int = 3
DESTRUCTIVE_RETRY_BUDGET: int = 1   # One retry max for destructive ops
IRREVERSIBLE_RETRY_BUDGET: int = 0  # No retries for irreversible without new evidence

# ── Escalation Thresholds ────────────────────────────────────

ESCALATION_CONFIDENCE_FLOOR: float = 0.60  # Below this → mandatory escalation
CONTRADICTION_ESCALATION_COUNT: int = 1    # Any contradiction → escalate

# ── Blast Radius Thresholds ──────────────────────────────────

WIDE_BLAST_RADIUS_THRESHOLD: int = 10  # >10 affected items = wide
MODERATE_BLAST_RADIUS_THRESHOLD: int = 3
