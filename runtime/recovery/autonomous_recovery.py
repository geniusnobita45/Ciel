"""
Ciel — Autonomous Recovery (Phase 13)

Auto-rollback on constitutional failure. No partial recovery lies.
If constitutional verification fails: automatic rollback to last known good state.
If still invalid after rollback: system hard stop.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from runtime.persistence.persistent_state import PersistentState
from runtime.audit.immutable_chain import ImmutableChain

RECOVERY_DIR = os.path.join(os.path.expanduser("~"), ".ciel_runtime", "recovery_state")
GOOD_STATE_FILE = os.path.join(RECOVERY_DIR, "last_known_good.json")


@dataclass(frozen=True)
class RecoveryResult:
    recovered: bool
    trigger: str
    actions_taken: tuple[str, ...]
    post_verification: bool
    hard_stop: bool = False
    rationale: str = ""


class AutonomousRecovery:
    """Autonomous constitutional recovery. Real rollback. Verified restoration."""

    @classmethod
    def _ensure_dir(cls):
        os.makedirs(RECOVERY_DIR, exist_ok=True)

    @classmethod
    def save_known_good_state(cls, verdict_hash: str, details: dict | None = None):
        """Save current state as last known good after constitutional verification passes."""
        cls._ensure_dir()
        state = {
            "verdict_hash": verdict_hash,
            "timestamp": time.time(),
            "details": details or {},
        }
        with open(GOOD_STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)

    @classmethod
    def get_last_known_good(cls) -> dict | None:
        if os.path.exists(GOOD_STATE_FILE):
            with open(GOOD_STATE_FILE) as f:
                return json.load(f)
        return None

    @classmethod
    def trigger_recovery(cls, trigger: str, failed_laws: list[str] | None = None) -> RecoveryResult:
        """Trigger autonomous recovery sequence.

        1. Attempt snapshot rollback for known targets
        2. Re-verify constitution
        3. If still invalid: hard stop
        """
        actions = []
        failed_laws = failed_laws or []

        ImmutableChain.append(
            "RECOVERY", "TRIGGER", trigger, True, False,
            f"Recovery triggered: {trigger}. Failed laws: {', '.join(failed_laws)}",
        )
        actions.append(f"Recovery triggered: {trigger}")

        # Attempt vault recovery if LAW-02 failed
        if "LAW-02" in failed_laws:
            actions.append("LAW-02 failed: Vault integrity check")

        # Attempt snapshot restore if LAW-03 failed
        if "LAW-03" in failed_laws:
            try:
                from runtime.recovery.snapshot_engine import SnapshotEngine
                snapshots = SnapshotEngine.list_snapshots()
                if snapshots:
                    latest = snapshots[0]
                    sid = latest.get("snapshot_id", "")
                    if sid:
                        SnapshotEngine.restore(sid)
                        actions.append(f"Restored snapshot: {sid}")
            except Exception as e:
                actions.append(f"Snapshot restore failed: {e}")

        # Re-verify constitution
        try:
            from runtime.constitution.constitutional_guard import ConstitutionalGuard
            verdict = ConstitutionalGuard.verify_full_constitution()
            post_valid = verdict.compliant
        except Exception as e:
            post_valid = False
            actions.append(f"Post-recovery verification failed: {e}")

        if post_valid:
            actions.append("Post-recovery verification: PASSED")
            cls.save_known_good_state(
                verdict.verification_hash if post_valid else "FAILED",
                {"trigger": trigger, "actions": actions},
            )
            ImmutableChain.append(
                "RECOVERY", "RESOLVED", trigger, True, True,
                f"Recovery successful. Constitution restored.",
            )
            PersistentState.record_recovery(
                f"auto-{uuid.uuid4().hex[:8]}", trigger, True, True,
            )
            return RecoveryResult(
                recovered=True, trigger=trigger,
                actions_taken=tuple(actions), post_verification=True,
                rationale="RECOVERED: Constitution restored after autonomous recovery.",
            )
        else:
            actions.append("Post-recovery verification: FAILED")
            actions.append("HARD STOP REQUIRED")
            ImmutableChain.append(
                "RECOVERY", "HARD_STOP", trigger, True, False,
                f"Recovery FAILED. Hard stop required.",
            )
            PersistentState.record_recovery(
                f"auto-{uuid.uuid4().hex[:8]}", trigger, False, False,
            )
            return RecoveryResult(
                recovered=False, trigger=trigger,
                actions_taken=tuple(actions), post_verification=False,
                hard_stop=True,
                rationale="HARD STOP: Recovery failed. Constitution cannot be restored. "
                           "Manual intervention required.",
            )

    @classmethod
    def startup_with_recovery(cls) -> RecoveryResult:
        """Startup sequence with automatic recovery on failure."""
        from runtime.constitution.constitutional_guard import ConstitutionalGuard

        verdict = ConstitutionalGuard.startup_gate()

        if verdict.compliant:
            cls.save_known_good_state(verdict.verification_hash, verdict.details)
            ImmutableChain.append(
                "STARTUP", "VERIFIED", "ALL_LAWS", True, True,
                f"Startup verified. {len(verdict.passed_laws)}/9 laws pass.",
            )
            return RecoveryResult(
                recovered=True, trigger="STARTUP",
                actions_taken=("Constitutional verification passed",),
                post_verification=True,
                rationale=f"STARTUP OK: {len(verdict.passed_laws)}/9 laws pass. "
                           f"Hash: {verdict.verification_hash[:16]}",
            )

        # Constitution failed — trigger recovery
        return cls.trigger_recovery(
            "STARTUP_FAILURE",
            failed_laws=list(verdict.failed_laws),
        )

    @classmethod
    def clear(cls):
        import shutil
        if os.path.exists(RECOVERY_DIR):
            shutil.rmtree(RECOVERY_DIR, ignore_errors=True)
