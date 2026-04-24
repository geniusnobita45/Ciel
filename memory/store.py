"""
Ciel — Memory Store

SQLite-backed persistent memory storage.

Design principles:
- Local-first: no network dependency
- WAL mode: atomic writes, crash-safe recovery
- UNIQUE constraint on memory_id: [C1] DB-enforced idempotency
- All multi-step writes in single transaction: [R1]
- Backup only from verified-clean database: [R2]
- No record is ever physically deleted

This is the persistence backbone of CIEL's memory.
Integrity > throughput. Always.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from memory.schemas import MemoryRecord, MemoryType, PlanContext
from utils.logger import get_logger

logger = get_logger("memory.store")


# ── SQL Schema ──────────────────────────────────────────────

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS memory_records (
    memory_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL DEFAULT 1,
    request_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    task_name TEXT NOT NULL,
    intent TEXT NOT NULL,
    original_command TEXT NOT NULL,
    final_status TEXT NOT NULL,
    execution_summary TEXT NOT NULL,
    structured_outcome TEXT NOT NULL,
    failure_reason TEXT,
    error_code TEXT,
    retries INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    confidence REAL NOT NULL,
    confidence_basis TEXT NOT NULL,
    created_at TEXT NOT NULL,
    executed_at TEXT NOT NULL,
    updated_at TEXT,
    expires_at TEXT,
    source_trace_refs TEXT NOT NULL DEFAULT '[]',
    trace_source TEXT NOT NULL DEFAULT 'state_manager_full',
    supersedes TEXT,
    superseded_by TEXT,
    contradiction_markers TEXT NOT NULL DEFAULT '[]',
    stale INTEGER NOT NULL DEFAULT 0,
    memory_type TEXT NOT NULL,
    is_plan_level INTEGER NOT NULL DEFAULT 0,
    plan_context TEXT
);
"""

_CREATE_INDICES = [
    "CREATE INDEX IF NOT EXISTS idx_memory_intent ON memory_records(intent);",
    "CREATE INDEX IF NOT EXISTS idx_memory_task_name ON memory_records(task_name);",
    "CREATE INDEX IF NOT EXISTS idx_memory_request_id ON memory_records(request_id);",
    "CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_records(memory_type);",
    "CREATE INDEX IF NOT EXISTS idx_memory_created_at ON memory_records(created_at);",
    "CREATE INDEX IF NOT EXISTS idx_memory_confidence ON memory_records(confidence);",
    "CREATE INDEX IF NOT EXISTS idx_memory_stale ON memory_records(stale);",
    "CREATE INDEX IF NOT EXISTS idx_memory_superseded ON memory_records(superseded_by);",
]


# ── Exceptions ──────────────────────────────────────────────

class DuplicateMemoryError(Exception):
    """Raised when memory_id already exists (UNIQUE violation)."""

    def __init__(self, memory_id: str) -> None:
        self.memory_id = memory_id
        super().__init__(
            f"Duplicate memory_id: '{memory_id}'. "
            f"Record already exists. [C1]"
        )


class MemoryNotFoundError(Exception):
    """Raised when a requested memory_id does not exist."""

    def __init__(self, memory_id: str) -> None:
        self.memory_id = memory_id
        super().__init__(f"Memory record not found: '{memory_id}'")


class MemoryStoreUnavailableError(Exception):
    """Raised when the store cannot be accessed."""


# ── Record ↔ Row Conversion ─────────────────────────────────

def _record_to_row(record: MemoryRecord) -> dict[str, Any]:
    """Convert a MemoryRecord to a flat dict for SQLite INSERT."""
    return {
        "memory_id": record.memory_id,
        "version": record.version,
        "request_id": record.request_id,
        "task_id": record.task_id,
        "task_name": record.task_name,
        "intent": record.intent,
        "original_command": record.original_command,
        "final_status": record.final_status,
        "execution_summary": record.execution_summary,
        "structured_outcome": json.dumps(record.structured_outcome),
        "failure_reason": record.failure_reason,
        "error_code": record.error_code,
        "retries": record.retries,
        "duration_ms": record.duration_ms,
        "confidence": record.confidence,
        "confidence_basis": record.confidence_basis,
        "created_at": record.created_at.isoformat(),
        "executed_at": record.executed_at.isoformat(),
        "updated_at": (
            record.updated_at.isoformat() if record.updated_at else None
        ),
        "expires_at": (
            record.expires_at.isoformat() if record.expires_at else None
        ),
        "source_trace_refs": json.dumps(record.source_trace_refs),
        "trace_source": record.trace_source,
        "supersedes": record.supersedes,
        "superseded_by": record.superseded_by,
        "contradiction_markers": json.dumps(record.contradiction_markers),
        "stale": 1 if record.stale else 0,
        "memory_type": record.memory_type,
        "is_plan_level": 1 if record.is_plan_level else 0,
        "plan_context": (
            record.plan_context.model_dump_json()
            if record.plan_context
            else None
        ),
    }


def _row_to_record(row: aiosqlite.Row) -> MemoryRecord:
    """Convert a SQLite row to a MemoryRecord."""
    data = dict(row)

    # Parse JSON fields
    data["structured_outcome"] = json.loads(data["structured_outcome"])
    data["source_trace_refs"] = json.loads(data["source_trace_refs"])
    data["contradiction_markers"] = json.loads(data["contradiction_markers"])

    # Parse datetime fields
    data["created_at"] = datetime.fromisoformat(data["created_at"])
    data["executed_at"] = datetime.fromisoformat(data["executed_at"])
    data["updated_at"] = (
        datetime.fromisoformat(data["updated_at"])
        if data["updated_at"]
        else None
    )
    data["expires_at"] = (
        datetime.fromisoformat(data["expires_at"])
        if data["expires_at"]
        else None
    )

    # Parse boolean fields
    data["stale"] = bool(data["stale"])
    data["is_plan_level"] = bool(data["is_plan_level"])

    # Parse PlanContext
    data["plan_context"] = (
        PlanContext.model_validate_json(data["plan_context"])
        if data["plan_context"]
        else None
    )

    return MemoryRecord(**data)


# ── INSERT SQL ──────────────────────────────────────────────

_INSERT_SQL = """
INSERT INTO memory_records (
    memory_id, version, request_id, task_id, task_name, intent,
    original_command, final_status, execution_summary,
    structured_outcome, failure_reason, error_code, retries,
    duration_ms, confidence, confidence_basis,
    created_at, executed_at, updated_at, expires_at,
    source_trace_refs, trace_source, supersedes, superseded_by,
    contradiction_markers, stale, memory_type, is_plan_level,
    plan_context
) VALUES (
    :memory_id, :version, :request_id, :task_id, :task_name, :intent,
    :original_command, :final_status, :execution_summary,
    :structured_outcome, :failure_reason, :error_code, :retries,
    :duration_ms, :confidence, :confidence_basis,
    :created_at, :executed_at, :updated_at, :expires_at,
    :source_trace_refs, :trace_source, :supersedes, :superseded_by,
    :contradiction_markers, :stale, :memory_type, :is_plan_level,
    :plan_context
)
"""

_UPDATE_SQL = """
UPDATE memory_records
SET confidence = :confidence,
    superseded_by = :superseded_by,
    updated_at = :updated_at,
    contradiction_markers = :contradiction_markers,
    stale = :stale
WHERE memory_id = :memory_id
"""


# ── Memory Store ─────────────────────────────────────────────

class MemoryStore:
    """SQLite-backed persistent memory storage.

    Guarantees:
    - memory_id uniqueness via PRIMARY KEY (UNIQUE) constraint [C1]
    - Atomic multi-record writes via single transaction [R1]
    - WAL mode for crash-safe recovery
    - No physical deletion — ever
    - Backup only from verified-clean state [R2]
    """

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = Path(db_path)
        self._backup_path = self._db_path.with_suffix(".db.bak")
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Open connection, set WAL mode, create schema, run integrity.

        [R2] Integrity check runs BEFORE backup, not after.
        """
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

        self._db = await aiosqlite.connect(str(self._db_path))
        self._db.row_factory = aiosqlite.Row

        # WAL mode for crash safety and concurrent reads
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA foreign_keys=ON")

        # Create schema
        await self._db.execute(_CREATE_TABLE)
        for idx_sql in _CREATE_INDICES:
            await self._db.execute(idx_sql)
        await self._db.commit()

        # [R2] Integrity check BEFORE backup
        await self._integrity_check_and_backup()

        logger.info(
            "memory_store_initialized",
            db_path=str(self._db_path),
        )

    async def _integrity_check_and_backup(self) -> None:
        """[R2] Verify integrity, then backup from clean state only."""
        async with self._db.execute("PRAGMA integrity_check") as cursor:
            result = await cursor.fetchone()

        if result and result[0] == "ok":
            # Database is clean — safe to backup
            try:
                # Force WAL checkpoint before backup
                await self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                shutil.copy2(str(self._db_path), str(self._backup_path))
                logger.info("memory_backup_created", path=str(self._backup_path))
            except OSError as e:
                logger.warning("memory_backup_failed", error=str(e))
        else:
            logger.critical(
                "memory_db_integrity_failure",
                result=result[0] if result else "unknown",
            )
            await self._attempt_restore()

    async def _attempt_restore(self) -> None:
        """Attempt to restore from backup. Last resort: start fresh."""
        if self._db:
            await self._db.close()
            self._db = None

        if self._backup_path.exists():
            logger.warning("memory_restoring_from_backup")
            shutil.copy2(str(self._backup_path), str(self._db_path))
            self._db = await aiosqlite.connect(str(self._db_path))
            self._db.row_factory = aiosqlite.Row

            # Verify backup integrity
            async with self._db.execute("PRAGMA integrity_check") as cursor:
                result = await cursor.fetchone()

            if result and result[0] == "ok":
                logger.info("memory_restored_from_backup")
                return

            logger.critical("memory_backup_also_corrupt")
            await self._db.close()

        # Last resort: start fresh
        logger.critical("memory_starting_fresh")
        self._db_path.unlink(missing_ok=True)
        self._db = await aiosqlite.connect(str(self._db_path))
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute(_CREATE_TABLE)
        for idx_sql in _CREATE_INDICES:
            await self._db.execute(idx_sql)
        await self._db.commit()

    async def close(self) -> None:
        """Close the database connection. Force WAL checkpoint."""
        if self._db:
            try:
                await self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except Exception:
                pass  # Best effort on shutdown
            await self._db.close()
            self._db = None
            logger.info("memory_store_closed")

    # ── Write Operations ────────────────────────────────────

    async def insert(self, record: MemoryRecord) -> None:
        """Insert a single memory record.

        [C1] Duplicate memory_id raises DuplicateMemoryError
        via SQLite UNIQUE constraint — not application-level check.

        Raises:
            DuplicateMemoryError: If memory_id already exists.
            MemoryStoreUnavailableError: If store is not initialized.
        """
        self._ensure_open()

        row = _record_to_row(record)
        try:
            await self._db.execute(_INSERT_SQL, row)
            await self._db.commit()
        except aiosqlite.IntegrityError as e:
            if "UNIQUE" in str(e).upper() or "PRIMARY" in str(e).upper():
                raise DuplicateMemoryError(record.memory_id) from e
            raise

        logger.info(
            "memory_record_written",
            memory_id=record.memory_id,
            memory_type=record.memory_type,
            confidence=record.confidence,
        )

    async def insert_batch(self, records: list[MemoryRecord]) -> None:
        """[R1] Insert multiple records in a single atomic transaction.

        Used for multi-step plans: N task records + 1 plan record.
        If ANY insert fails, ALL are rolled back. No partial writes.

        Raises:
            DuplicateMemoryError: If any memory_id already exists.
        """
        self._ensure_open()

        if not records:
            return

        try:
            async with self._db.cursor() as cursor:
                await cursor.execute("BEGIN EXCLUSIVE")
                try:
                    for record in records:
                        row = _record_to_row(record)
                        await cursor.execute(_INSERT_SQL, row)
                    await self._db.commit()
                except aiosqlite.IntegrityError as e:
                    await self._db.rollback()
                    # Find which record caused the conflict
                    if "UNIQUE" in str(e).upper() or "PRIMARY" in str(e).upper():
                        raise DuplicateMemoryError(
                            f"batch:{[r.memory_id for r in records]}"
                        ) from e
                    raise
                except Exception:
                    await self._db.rollback()
                    raise
        except DuplicateMemoryError:
            raise
        except Exception as e:
            logger.error(
                "memory_batch_write_failed",
                count=len(records),
                error=str(e),
            )
            raise

        logger.info(
            "memory_batch_written",
            count=len(records),
            memory_ids=[r.memory_id for r in records],
        )

    async def update(
        self,
        memory_id: str,
        *,
        confidence: float | None = None,
        superseded_by: str | None = None,
        contradiction_markers: list[str] | None = None,
        stale: bool | None = None,
    ) -> MemoryRecord:
        """Update mutable fields on an existing record.

        Only specific fields are updatable — the immutable core
        (provenance, outcome, lineage) is NEVER modified.

        Returns the updated record.

        Raises:
            MemoryNotFoundError: If memory_id does not exist.
        """
        self._ensure_open()

        current = await self.get(memory_id)
        if current is None:
            raise MemoryNotFoundError(memory_id)

        now = datetime.now(timezone.utc)

        params = {
            "memory_id": memory_id,
            "confidence": (
                confidence if confidence is not None else current.confidence
            ),
            "superseded_by": (
                superseded_by
                if superseded_by is not None
                else current.superseded_by
            ),
            "updated_at": now.isoformat(),
            "contradiction_markers": json.dumps(
                contradiction_markers
                if contradiction_markers is not None
                else current.contradiction_markers
            ),
            "stale": (
                1 if (stale if stale is not None else current.stale) else 0
            ),
        }

        await self._db.execute(_UPDATE_SQL, params)
        await self._db.commit()

        logger.info(
            "memory_record_updated",
            memory_id=memory_id,
            confidence=params["confidence"],
        )

        return await self.get(memory_id)

    # ── Read Operations ─────────────────────────────────────

    async def get(self, memory_id: str) -> MemoryRecord | None:
        """Retrieve a single record by memory_id."""
        self._ensure_open()

        async with self._db.execute(
            "SELECT * FROM memory_records WHERE memory_id = ?",
            (memory_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            return _row_to_record(row)

    async def get_by_request_id(
        self,
        request_id: str,
    ) -> list[MemoryRecord]:
        """Retrieve all records for a given request_id."""
        self._ensure_open()

        async with self._db.execute(
            "SELECT * FROM memory_records WHERE request_id = ? "
            "ORDER BY created_at ASC",
            (request_id,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [_row_to_record(row) for row in rows]

    async def query(
        self,
        *,
        intent: str | None = None,
        task_name: str | None = None,
        memory_type: str | None = None,
        min_confidence: float = 0.0,
        include_stale: bool = False,
        include_superseded: bool = False,
        since: datetime | None = None,
        limit: int = 50,
    ) -> list[MemoryRecord]:
        """Query records with filtering.

        Default behavior excludes stale and superseded records.
        """
        self._ensure_open()

        conditions: list[str] = []
        params: list[Any] = []

        if intent is not None:
            conditions.append("intent = ?")
            params.append(intent)

        if task_name is not None:
            conditions.append("task_name = ?")
            params.append(task_name)

        if memory_type is not None:
            conditions.append("memory_type = ?")
            params.append(memory_type)

        conditions.append("confidence >= ?")
        params.append(min_confidence)

        if not include_stale:
            conditions.append("stale = 0")

        if not include_superseded:
            conditions.append("superseded_by IS NULL")

        if since is not None:
            conditions.append("created_at >= ?")
            params.append(since.isoformat())

        where = " AND ".join(conditions)
        sql = (
            f"SELECT * FROM memory_records WHERE {where} "
            f"ORDER BY created_at DESC LIMIT ?"
        )
        params.append(limit)

        async with self._db.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return [_row_to_record(row) for row in rows]

    async def count(self) -> int:
        """Return total number of records in the store."""
        self._ensure_open()

        async with self._db.execute(
            "SELECT COUNT(*) FROM memory_records",
        ) as cursor:
            result = await cursor.fetchone()
            return result[0] if result else 0

    async def exists(self, memory_id: str) -> bool:
        """Check if a memory_id exists."""
        self._ensure_open()

        async with self._db.execute(
            "SELECT 1 FROM memory_records WHERE memory_id = ? LIMIT 1",
            (memory_id,),
        ) as cursor:
            return await cursor.fetchone() is not None

    # ── Correction Support ──────────────────────────────────

    async def get_version(self, memory_id: str) -> int | None:
        """Get the current version of a record. None if not found."""
        self._ensure_open()

        async with self._db.execute(
            "SELECT version FROM memory_records WHERE memory_id = ?",
            (memory_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

    async def get_correction_chain(
        self,
        memory_id: str,
    ) -> list[MemoryRecord]:
        """Retrieve the full correction chain for a record.

        Traverses both forward (superseded_by) and backward (supersedes).
        Returns all versions in chronological order.
        """
        self._ensure_open()

        chain: list[MemoryRecord] = []
        visited: set[str] = set()

        # Walk backward to find v1
        current_id: str | None = memory_id
        root_id = memory_id

        while current_id and current_id not in visited:
            visited.add(current_id)
            record = await self.get(current_id)
            if record is None:
                break
            root_id = current_id
            current_id = record.supersedes

        # Walk forward from root
        visited.clear()
        current_id = root_id

        while current_id and current_id not in visited:
            visited.add(current_id)
            record = await self.get(current_id)
            if record is None:
                break
            chain.append(record)
            current_id = record.superseded_by

        return chain

    # ── Atomic Operations (Phase 4.2) ──────────────────────────

    async def atomic_mark_contradiction(
        self,
        record_a_id: str,
        record_b_id: str,
    ) -> None:
        """[H1 CRITICAL] Atomically mark two records as contradicting.

        Both markers are written in a single BEGIN EXCLUSIVE transaction.
        If EITHER write fails, NEITHER marker exists.
        No asymmetric contradiction state is possible.

        This is the most important atomic operation in the memory layer.
        Do NOT relax BEGIN EXCLUSIVE for performance.
        """
        self._ensure_open()

        now = datetime.now(timezone.utc).isoformat()

        try:
            await self._db.execute("BEGIN EXCLUSIVE")
            try:
                # Read current markers for A
                async with self._db.execute(
                    "SELECT contradiction_markers FROM memory_records "
                    "WHERE memory_id = ?",
                    (record_a_id,),
                ) as cursor:
                    row_a = await cursor.fetchone()
                    if row_a is None:
                        raise MemoryNotFoundError(record_a_id)
                    markers_a = json.loads(row_a[0])

                # Read current markers for B
                async with self._db.execute(
                    "SELECT contradiction_markers FROM memory_records "
                    "WHERE memory_id = ?",
                    (record_b_id,),
                ) as cursor:
                    row_b = await cursor.fetchone()
                    if row_b is None:
                        raise MemoryNotFoundError(record_b_id)
                    markers_b = json.loads(row_b[0])

                # Append B to A's markers (if missing)
                if record_b_id not in markers_a:
                    markers_a.append(record_b_id)

                # Append A to B's markers (if missing)
                if record_a_id not in markers_b:
                    markers_b.append(record_a_id)

                # Write both markers in same transaction
                await self._db.execute(
                    "UPDATE memory_records "
                    "SET contradiction_markers = ?, updated_at = ? "
                    "WHERE memory_id = ?",
                    (json.dumps(markers_a), now, record_a_id),
                )
                await self._db.execute(
                    "UPDATE memory_records "
                    "SET contradiction_markers = ?, updated_at = ? "
                    "WHERE memory_id = ?",
                    (json.dumps(markers_b), now, record_b_id),
                )

                await self._db.commit()
            except Exception:
                await self._db.rollback()
                raise
        except MemoryNotFoundError:
            raise
        except Exception as e:
            logger.error(
                "atomic_contradiction_mark_failed",
                record_a=record_a_id,
                record_b=record_b_id,
                error=str(e),
            )
            raise

        logger.info(
            "contradiction_marked",
            record_a=record_a_id,
            record_b=record_b_id,
        )

    async def atomic_supersede(
        self,
        old_record_id: str,
        new_record: MemoryRecord,
    ) -> None:
        """[C4] Atomically insert new record and update old record.

        In a single BEGIN EXCLUSIVE transaction:
        1. Insert the new record
        2. Set old.superseded_by = new.memory_id
        3. Set old.confidence = 0.0
        4. Set old.updated_at = now

        If ANY step fails, NEITHER change persists.
        No forked supersede chains.

        Raises:
            MemoryNotFoundError: If old_record_id does not exist.
            DuplicateMemoryError: If new_record.memory_id already exists.
        """
        self._ensure_open()

        now = datetime.now(timezone.utc).isoformat()
        new_row = _record_to_row(new_record)

        try:
            await self._db.execute("BEGIN EXCLUSIVE")
            try:
                # Verify old record exists
                async with self._db.execute(
                    "SELECT 1 FROM memory_records WHERE memory_id = ?",
                    (old_record_id,),
                ) as cursor:
                    if await cursor.fetchone() is None:
                        raise MemoryNotFoundError(old_record_id)

                # Insert new record
                await self._db.execute(_INSERT_SQL, new_row)

                # Update old record
                await self._db.execute(
                    "UPDATE memory_records "
                    "SET superseded_by = ?, confidence = 0.0, updated_at = ? "
                    "WHERE memory_id = ?",
                    (new_record.memory_id, now, old_record_id),
                )

                await self._db.commit()
            except aiosqlite.IntegrityError as e:
                await self._db.rollback()
                if "UNIQUE" in str(e).upper() or "PRIMARY" in str(e).upper():
                    raise DuplicateMemoryError(new_record.memory_id) from e
                raise
            except Exception:
                await self._db.rollback()
                raise
        except (MemoryNotFoundError, DuplicateMemoryError):
            raise
        except Exception as e:
            logger.error(
                "atomic_supersede_failed",
                old_id=old_record_id,
                new_id=new_record.memory_id,
                error=str(e),
            )
            raise

        logger.info(
            "record_superseded",
            old_id=old_record_id,
            new_id=new_record.memory_id,
            new_version=new_record.version,
        )

    # ── Integrity ────────────────────────────────────────────

    async def integrity_check(self) -> str:
        """Run SQLite integrity check. Returns 'ok' or error details."""
        self._ensure_open()

        async with self._db.execute("PRAGMA integrity_check") as cursor:
            result = await cursor.fetchone()
            return result[0] if result else "unknown"

    # ── Internal ─────────────────────────────────────────────

    def _ensure_open(self) -> None:
        if self._db is None:
            raise MemoryStoreUnavailableError(
                "MemoryStore not initialized. Call initialize() first."
            )

    @property
    def is_open(self) -> bool:
        return self._db is not None
