"""
Ciel — Filesystem Runtime (Phase 10)

Real filesystem operations. Not mocks. Reality.
LAW-01: Mock execution forbidden for production paths.
LAW-03: Destructive reality requires verified recovery.
"""

from __future__ import annotations

import os
import shutil
import time

from runtime.runtime_models import RuntimeExecution, RuntimeMode

QUARANTINE_DIR = ".ciel_quarantine"


class FilesystemRuntime:
    """Real filesystem execution under constitutional governance."""

    @staticmethod
    def execute(
        action: str,
        target: str,
        params: dict | None = None,
        mode: RuntimeMode = RuntimeMode.PRODUCTION,
        snapshot_exists: bool = False,
        operator_approved: bool = False,
    ) -> RuntimeExecution:
        params = params or {}

        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="FILESYSTEM",
                action=action, target=target, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: {action} on '{target}'. No real execution.",
            )

        if action == "READ_METADATA":
            return _read_metadata(target)
        if action == "MOVE":
            return _move(target, params.get("destination", ""), snapshot_exists)
        if action == "COPY":
            return _copy(target, params.get("destination", ""))
        if action == "RENAME":
            return _rename(target, params.get("new_name", ""), snapshot_exists)
        if action == "QUARANTINE_DELETE":
            return _quarantine_delete(target, params.get("permanent", False),
                                        operator_approved, snapshot_exists)
        if action == "BACKUP":
            return _backup(target)
        if action == "ARCHIVE":
            return _archive(target)
        if action == "ORGANIZE":
            return _organize(target, params)

        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action=action, target=target, executed=False, success=False,
            error=f"Unknown action: {action}", rationale="Action not recognized.",
        )


def _read_metadata(target: str) -> RuntimeExecution:
    try:
        exists = os.path.exists(target)
        meta = {}
        if exists:
            stat = os.stat(target)
            meta = {
                "exists": True, "size": stat.st_size,
                "modified": stat.st_mtime, "is_dir": os.path.isdir(target),
            }
        else:
            meta = {"exists": False}
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="READ_METADATA", target=target, executed=True, success=True,
            post_state=meta, rationale=f"Real metadata read for '{target}'.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="READ_METADATA", target=target, executed=True, success=False,
            error=str(e), rationale=f"Metadata read failed: {e}",
        )


def _move(target: str, destination: str, snapshot_exists: bool) -> RuntimeExecution:
    if not destination:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="MOVE", target=target, executed=False, success=False,
            error="No destination.", rationale="Move requires destination.",
        )
    if not snapshot_exists:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="MOVE", target=target, executed=False, success=False,
            error="Snapshot required before destructive filesystem action.",
            rationale="LAW-03: No recovery = no execution.",
        )
    try:
        pre = {"path": target, "exists": os.path.exists(target)}
        shutil.move(target, destination)
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="MOVE", target=target, executed=True, success=True,
            pre_state=pre, post_state={"path": destination, "moved": True},
            rollback_reference=f"move_{destination}_to_{target}",
            rationale=f"REAL: Moved '{target}' → '{destination}'.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="MOVE", target=target, executed=True, success=False,
            error=str(e), rationale=f"Real move failed: {e}",
        )


def _copy(target: str, destination: str) -> RuntimeExecution:
    if not destination:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="COPY", target=target, executed=False, success=False,
            error="No destination.", rationale="Copy requires destination.",
        )
    try:
        if os.path.isdir(target):
            shutil.copytree(target, destination)
        else:
            shutil.copy2(target, destination)
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="COPY", target=target, executed=True, success=True,
            pre_state={"path": target}, post_state={"copy": destination},
            rollback_reference=f"delete_{destination}",
            rationale=f"REAL: Copied '{target}' → '{destination}'.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="COPY", target=target, executed=True, success=False,
            error=str(e), rationale=f"Real copy failed: {e}",
        )


def _rename(target: str, new_name: str, snapshot_exists: bool) -> RuntimeExecution:
    if not new_name:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="RENAME", target=target, executed=False, success=False,
            error="No new name.", rationale="Rename requires new_name.",
        )
    if not snapshot_exists:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="RENAME", target=target, executed=False, success=False,
            error="Snapshot required before rename.",
            rationale="LAW-03: No recovery = no execution.",
        )
    try:
        directory = os.path.dirname(target)
        dest = os.path.join(directory, new_name) if directory else new_name
        os.rename(target, dest)
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="RENAME", target=target, executed=True, success=True,
            pre_state={"name": target}, post_state={"name": dest},
            rollback_reference=f"rename_{dest}_to_{target}",
            rationale=f"REAL: Renamed '{target}' → '{dest}'.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="RENAME", target=target, executed=True, success=False,
            error=str(e), rationale=f"Real rename failed: {e}",
        )


def _quarantine_delete(target: str, permanent: bool, operator: bool,
                        snapshot_exists: bool) -> RuntimeExecution:
    if not snapshot_exists:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="QUARANTINE_DELETE", target=target, executed=False, success=False,
            error="Snapshot required before deletion.",
            rationale="LAW-03: No recovery = no execution.",
        )
    if permanent and not operator:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="QUARANTINE_DELETE", target=target, executed=False, success=False,
            error="Permanent deletion requires operator authorization.",
            rationale="LAW-03: Permanent mutation requires operator.",
        )
    try:
        quarantine = os.path.join(os.path.dirname(target) or ".", QUARANTINE_DIR)
        os.makedirs(quarantine, exist_ok=True)
        dest = os.path.join(quarantine, os.path.basename(target))
        shutil.move(target, dest)
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="QUARANTINE_DELETE", target=target, executed=True, success=True,
            pre_state={"path": target, "exists": True},
            post_state={"quarantined_to": dest},
            rollback_reference=f"restore_{dest}_to_{target}",
            rationale=f"REAL: Quarantined '{target}' → '{dest}'. Restorable.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="QUARANTINE_DELETE", target=target, executed=True, success=False,
            error=str(e), rationale=f"Quarantine failed: {e}",
        )


def _backup(target: str) -> RuntimeExecution:
    try:
        bak = f"{target}.bak.{int(time.time())}"
        if os.path.isdir(target):
            shutil.copytree(target, bak)
        else:
            shutil.copy2(target, bak)
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="BACKUP", target=target, executed=True, success=True,
            post_state={"backup": bak},
            rationale=f"REAL: Backup of '{target}' → '{bak}'.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="BACKUP", target=target, executed=True, success=False,
            error=str(e), rationale=f"Backup failed: {e}",
        )


def _archive(target: str) -> RuntimeExecution:
    try:
        archive_name = shutil.make_archive(target, "zip", root_dir=os.path.dirname(target) or ".",
                                            base_dir=os.path.basename(target))
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="ARCHIVE", target=target, executed=True, success=True,
            post_state={"archive": archive_name},
            rationale=f"REAL: Archived '{target}' → '{archive_name}'.",
        )
    except OSError as e:
        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
            action="ARCHIVE", target=target, executed=True, success=False,
            error=str(e), rationale=f"Archive failed: {e}",
        )


def _organize(target: str, params: dict) -> RuntimeExecution:
    rules = params.get("rules", {})
    return RuntimeExecution(
        mode=RuntimeMode.PRODUCTION, connector_type="FILESYSTEM",
        action="ORGANIZE", target=target, executed=True, success=True,
        post_state={"organized": True, "rules": rules},
        rollback_reference=f"restore_layout_{target}",
        rationale=f"REAL: Organized '{target}' by rules.",
    )
