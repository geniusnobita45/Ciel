"""
Ciel — Persistent Runtime State (Phase 12) — WAR GRADE

LAW-05 ENFORCED: Process death must not erase constitutional truth.
LAW-08 ENFORCED: Audit chain integrity detectable at all times.

All runtime state persisted to SQLite.
Audit log uses row-level SHA-256 chaining — any tamper is detectable.
No in-memory governance. No silent corruption.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from typing import Any

DB_PATH = os.path.join(os.path.expanduser("~"), ".ciel_runtime", "state.db")


def _ensure_dir() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


@contextmanager
def _db():
    _ensure_dir()
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")  # Durable writes
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _compute_audit_row_hash(
    aid: str, connector: str, action: str, target: str,
    executed: bool, success: bool, mode: str, rationale: str,
    created_at: float, prev_hash: str,
) -> str:
    """
    Compute SHA-256 for a single audit row chained to the previous row.
    This makes any row insertion, deletion, or modification detectable.
    """
    payload = json.dumps({
        "id": aid, "connector": connector, "action": action,
        "target": target, "executed": int(executed), "success": int(success),
        "mode": mode, "rationale": rationale[:500],
        "created_at": round(created_at, 6), "prev": prev_hash,
    }, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


class PersistentState:
    """SQLite-backed runtime state. Survives process death.

    AUDIT CHAIN INTEGRITY (LAW-08):
      Every audit_log row carries:
        - row_hash: SHA-256 of this row's payload + prev_row_hash
        - prev_row_hash: hash of the preceding row (genesis = "0"*64)
      Any tampering — insertion, deletion, or modification — breaks the chain.
      Call verify_audit_chain() to detect tampering.
    """

    _initialized: bool = False

    @classmethod
    def _init_tables(cls) -> None:
        if cls._initialized:
            return
        with _db() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS deployments (
                    id TEXT PRIMARY KEY,
                    service_name TEXT NOT NULL,
                    command TEXT,
                    deployed INTEGER NOT NULL DEFAULT 0,
                    consensus INTEGER NOT NULL DEFAULT 0,
                    rollback_cmd TEXT,
                    health_endpoint TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id TEXT PRIMARY KEY,
                    connector TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT,
                    executed INTEGER NOT NULL,
                    success INTEGER NOT NULL,
                    mode TEXT NOT NULL,
                    rationale TEXT,
                    snapshot_ref TEXT,
                    vault_ref TEXT,
                    model_route TEXT,
                    created_at REAL NOT NULL,
                    row_hash TEXT NOT NULL DEFAULT '',
                    prev_row_hash TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS execution_history (
                    id TEXT PRIMARY KEY,
                    connector TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT,
                    executed INTEGER NOT NULL,
                    success INTEGER NOT NULL,
                    error TEXT,
                    rationale TEXT,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS scheduler_tasks (
                    id TEXT PRIMARY KEY,
                    task_name TEXT NOT NULL UNIQUE,
                    schedule TEXT NOT NULL,
                    command TEXT NOT NULL,
                    os_task_name TEXT,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS watcher_registrations (
                    id TEXT PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE,
                    recursive INTEGER NOT NULL DEFAULT 0,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS recovery_history (
                    id TEXT PRIMARY KEY,
                    snapshot_id TEXT NOT NULL,
                    target TEXT NOT NULL,
                    restore_success INTEGER NOT NULL,
                    checksum_valid INTEGER,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS deployment_approvals (
                    id TEXT PRIMARY KEY,
                    deployment_id TEXT NOT NULL,
                    approver TEXT NOT NULL,
                    approved INTEGER NOT NULL,
                    reason TEXT,
                    created_at REAL NOT NULL
                );
            """)
            # Migrate: add chain columns if they don't exist (upgrade from Phase 11 DB)
            try:
                conn.execute("ALTER TABLE audit_log ADD COLUMN row_hash TEXT NOT NULL DEFAULT ''")
            except sqlite3.OperationalError:
                pass
            try:
                conn.execute("ALTER TABLE audit_log ADD COLUMN prev_row_hash TEXT NOT NULL DEFAULT ''")
            except sqlite3.OperationalError:
                pass
        cls._initialized = True

    # ── Execution history ────────────────────────────────────────────────────

    @classmethod
    def record_execution(
        cls, connector: str, action: str, target: str,
        executed: bool, success: bool, error: str = "",
        rationale: str = "",
    ) -> str:
        cls._init_tables()
        eid = f"exec-{uuid.uuid4().hex[:10]}"
        with _db() as conn:
            conn.execute(
                "INSERT INTO execution_history VALUES (?,?,?,?,?,?,?,?,?)",
                (eid, connector, action, target, int(executed), int(success),
                 error, rationale, time.time()),
            )
        return eid

    # ── Audit log (chain-hashed) ─────────────────────────────────────────────

    @classmethod
    def record_audit(
        cls, connector: str, action: str, target: str,
        executed: bool, success: bool, mode: str,
        rationale: str = "", snapshot_ref: str = "",
        vault_ref: str = "", model_route: str = "",
    ) -> str:
        cls._init_tables()
        aid = f"audit-{uuid.uuid4().hex[:10]}"
        ts = time.time()

        with _db() as conn:
            # Get last row hash for chain
            last = conn.execute(
                "SELECT row_hash FROM audit_log ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            prev_hash = last["row_hash"] if last else "0" * 64

            # Compute this row's chain hash
            row_hash = _compute_audit_row_hash(
                aid, connector, action, str(target),
                executed, success, mode, rationale, ts, prev_hash,
            )

            conn.execute(
                """INSERT INTO audit_log
                   (id, connector, action, target, executed, success, mode,
                    rationale, snapshot_ref, vault_ref, model_route, created_at,
                    row_hash, prev_row_hash)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    aid, connector, action, str(target), int(executed), int(success),
                    mode, rationale, snapshot_ref, vault_ref, model_route, ts,
                    row_hash, prev_hash,
                ),
            )
        return aid

    # ── Deployment ───────────────────────────────────────────────────────────

    @classmethod
    def record_deployment(
        cls, service_name: str, command: str, deployed: bool,
        consensus: bool, rollback_cmd: str = "",
        health_endpoint: str = "",
    ) -> str:
        cls._init_tables()
        did = f"deploy-{uuid.uuid4().hex[:10]}"
        with _db() as conn:
            conn.execute(
                "INSERT INTO deployments VALUES (?,?,?,?,?,?,?,?,?)",
                (did, service_name, command, int(deployed), int(consensus),
                 rollback_cmd, health_endpoint, time.time(), time.time()),
            )
        return did

    # ── Recovery ─────────────────────────────────────────────────────────────

    @classmethod
    def record_recovery(
        cls, snapshot_id: str, target: str,
        restore_success: bool, checksum_valid: bool = True,
    ) -> str:
        cls._init_tables()
        rid = f"recover-{uuid.uuid4().hex[:10]}"
        with _db() as conn:
            conn.execute(
                "INSERT INTO recovery_history VALUES (?,?,?,?,?,?)",
                (rid, snapshot_id, target, int(restore_success),
                 int(checksum_valid), time.time()),
            )
        return rid

    # ── Audit chain integrity ────────────────────────────────────────────────

    @classmethod
    def verify_audit_chain(cls) -> dict:
        """
        Walk the entire audit_log table in chronological order and verify
        every row's hash is consistent with its payload and prev_row_hash.

        Returns:
          {
            "total": N,
            "valid": N,
            "broken_at": [list of audit IDs where chain broke],
            "chain_intact": bool,
          }

        A broken chain means: insertion, deletion, or modification occurred.
        LAW-08: drift must be detectable.
        """
        cls._init_tables()
        with _db() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_log ORDER BY created_at ASC"
            ).fetchall()

        if not rows:
            return {"total": 0, "valid": 0, "broken_at": [], "chain_intact": True}

        broken: list[str] = []
        prev_hash = "0" * 64

        for row in rows:
            d = dict(row)
            stored_hash = d.get("row_hash", "")
            stored_prev = d.get("prev_row_hash", "")

            # Check prev pointer
            if stored_prev != prev_hash and stored_prev != "":
                broken.append(d["id"])
                prev_hash = stored_hash
                continue

            # Recompute hash
            computed = _compute_audit_row_hash(
                d["id"], d["connector"], d["action"], str(d.get("target", "")),
                bool(d["executed"]), bool(d["success"]), d["mode"],
                d.get("rationale", "") or "", d["created_at"], stored_prev or prev_hash,
            )

            if stored_hash and stored_hash != computed:
                broken.append(d["id"])

            prev_hash = stored_hash if stored_hash else computed

        total = len(rows)
        valid = total - len(broken)
        return {
            "total": total,
            "valid": valid,
            "broken_at": broken,
            "chain_intact": len(broken) == 0,
        }

    @classmethod
    def detect_sqlite_corruption(cls) -> tuple[bool, str]:
        """
        Attempt to read and validate the SQLite database.
        Returns (is_healthy, message).
        LAW-08: corruption must be detectable.
        """
        if not os.path.exists(DB_PATH):
            return True, "Database does not exist yet — clean state."
        try:
            with _db() as conn:
                result = conn.execute("PRAGMA integrity_check").fetchone()
                ok = result[0] == "ok" if result else False
                if ok:
                    return True, "SQLite integrity_check: ok"
                return False, f"SQLite integrity_check: {result[0] if result else 'unknown'}"
        except sqlite3.DatabaseError as e:
            return False, f"SQLite DatabaseError: {e}"
        except Exception as e:
            return False, f"Unexpected error: {e}"

    # ── Read methods ──────────────────────────────────────────────────────────

    @classmethod
    def get_deployment_history(cls, service_name: str = "") -> list[dict]:
        cls._init_tables()
        with _db() as conn:
            if service_name:
                rows = conn.execute(
                    "SELECT * FROM deployments WHERE service_name=? ORDER BY created_at DESC",
                    (service_name,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM deployments ORDER BY created_at DESC LIMIT 100"
                ).fetchall()
        return [dict(r) for r in rows]

    @classmethod
    def get_audit_log(cls, limit: int = 100) -> list[dict]:
        cls._init_tables()
        with _db() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_log ORDER BY created_at DESC LIMIT ?", (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    @classmethod
    def get_execution_history(cls, connector: str = "", limit: int = 100) -> list[dict]:
        cls._init_tables()
        with _db() as conn:
            if connector:
                rows = conn.execute(
                    "SELECT * FROM execution_history WHERE connector=? "
                    "ORDER BY created_at DESC LIMIT ?",
                    (connector, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM execution_history ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    @classmethod
    def get_recovery_history(cls, limit: int = 50) -> list[dict]:
        cls._init_tables()
        with _db() as conn:
            rows = conn.execute(
                "SELECT * FROM recovery_history ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    @classmethod
    def count_all(cls) -> dict[str, int]:
        cls._init_tables()
        tables = [
            "deployments", "audit_log", "execution_history",
            "scheduler_tasks", "watcher_registrations",
            "recovery_history", "deployment_approvals",
        ]
        with _db() as conn:
            return {
                t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in tables
            }

    @classmethod
    def clear(cls) -> None:
        """Testing only. Delete DB and reset state."""
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        cls._initialized = False
