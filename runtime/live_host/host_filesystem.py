"""
Ciel — Host Filesystem (Live Host Integration)

Real file organization on real paths. Rollback snapshot before mutation.
Audit every move. No _test_* directories.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from runtime.live_host.host_paths import HostPaths
from runtime.recovery.snapshot_engine import SnapshotEngine
from runtime.audit.immutable_chain import ImmutableChain
from runtime.persistence.persistent_state import PersistentState


ORGANIZE_RULES = {
    ".jpg": "Images", ".jpeg": "Images", ".png": "Images", ".gif": "Images",
    ".bmp": "Images", ".svg": "Images", ".webp": "Images", ".ico": "Images",
    ".pdf": "Documents", ".doc": "Documents", ".docx": "Documents",
    ".xlsx": "Documents", ".xls": "Documents", ".pptx": "Documents",
    ".txt": "Documents", ".csv": "Documents", ".odt": "Documents",
    ".mp4": "Videos", ".avi": "Videos", ".mkv": "Videos", ".mov": "Videos",
    ".wmv": "Videos", ".flv": "Videos",
    ".mp3": "Music", ".wav": "Music", ".flac": "Music", ".aac": "Music",
    ".zip": "Archives", ".rar": "Archives", ".7z": "Archives",
    ".tar": "Archives", ".gz": "Archives",
    ".exe": "Installers", ".msi": "Installers",
    ".py": "Code", ".js": "Code", ".html": "Code", ".css": "Code",
    ".json": "Code", ".xml": "Code",
}


@dataclass(frozen=True)
class OrganizeResult:
    organized: bool
    source_path: str
    moves: tuple[dict[str, str], ...]
    snapshot_id: str
    files_moved: int
    folders_created: int
    rationale: str


@dataclass(frozen=True)
class CleanupResult:
    cleaned: bool
    target_path: str
    files_removed: int
    bytes_freed: int
    snapshot_id: str
    rationale: str


class HostFilesystem:
    """Real filesystem operations on real host paths."""

    @classmethod
    def organize_downloads(cls, operator_approved: bool = False) -> OrganizeResult:
        """Organize actual Downloads folder. Requires operator approval."""
        if not operator_approved:
            return OrganizeResult(
                organized=False, source_path="", moves=(), snapshot_id="",
                files_moved=0, folders_created=0,
                rationale="BLOCKED: Operator approval required for Downloads organization.",
            )

        dl = HostPaths.downloads()
        if not dl.exists:
            return OrganizeResult(
                organized=False, source_path=dl.path, moves=(), snapshot_id="",
                files_moved=0, folders_created=0,
                rationale=f"FAIL CLOSED: Downloads path not found: {dl.path}",
            )

        if not dl.writable:
            return OrganizeResult(
                organized=False, source_path=dl.path, moves=(), snapshot_id="",
                files_moved=0, folders_created=0,
                rationale=f"FAIL CLOSED: Downloads not writable: {dl.path}",
            )

        return cls._organize_directory(dl.path)

    @classmethod
    def organize_directory(cls, path: str, operator_approved: bool = False) -> OrganizeResult:
        """Organize any directory. Requires operator approval."""
        if not operator_approved:
            return OrganizeResult(
                organized=False, source_path=path, moves=(), snapshot_id="",
                files_moved=0, folders_created=0,
                rationale="BLOCKED: Operator approval required.",
            )

        if not os.path.exists(path):
            return OrganizeResult(
                organized=False, source_path=path, moves=(), snapshot_id="",
                files_moved=0, folders_created=0,
                rationale=f"FAIL CLOSED: Path does not exist: {path}",
            )

        return cls._organize_directory(path)

    @classmethod
    def _organize_directory(cls, path: str) -> OrganizeResult:
        """Internal: organize with snapshot + audit."""
        # STEP 1: Snapshot before mutation (LAW-03)
        snap = SnapshotEngine.create(path)
        if not snap.valid:
            return OrganizeResult(
                organized=False, source_path=path, moves=(), snapshot_id="",
                files_moved=0, folders_created=0,
                rationale=f"FAIL CLOSED: Snapshot failed before mutation: {snap.rationale}",
            )

        ImmutableChain.append("HOST_FS", "SNAPSHOT", path, True, True,
                               f"Pre-organize snapshot: {snap.snapshot_id}")

        # STEP 2: Enumerate files (only root-level files, not dirs)
        moves = []
        folders_created = set()

        for item in os.listdir(path):
            full = os.path.join(path, item)
            if not os.path.isfile(full):
                continue

            ext = os.path.splitext(item)[1].lower()
            folder = ORGANIZE_RULES.get(ext, "Other")
            dest_dir = os.path.join(path, folder)

            if not os.path.exists(dest_dir):
                os.makedirs(dest_dir)
                folders_created.add(folder)

            dest = os.path.join(dest_dir, item)
            # Handle name collision
            if os.path.exists(dest):
                base, ext_ = os.path.splitext(item)
                dest = os.path.join(dest_dir, f"{base}_{uuid.uuid4().hex[:6]}{ext_}")

            shutil.move(full, dest)
            moves.append({"file": item, "from": full, "to": dest, "folder": folder})

            ImmutableChain.append("HOST_FS", "MOVE", f"{item} -> {folder}/",
                                   True, True, f"Organized {item}")
            PersistentState.record_execution(
                "HOST_FS", "MOVE", f"{full} -> {dest}", True, True)

        return OrganizeResult(
            organized=True, source_path=path,
            moves=tuple(moves), snapshot_id=snap.snapshot_id,
            files_moved=len(moves), folders_created=len(folders_created),
            rationale=f"ORGANIZED: {len(moves)} files into {len(folders_created)} folders. "
                       f"Snapshot: {snap.snapshot_id}",
        )

    @classmethod
    def rollback(cls, snapshot_id: str) -> bool:
        """Rollback using snapshot. Real restore."""
        try:
            SnapshotEngine.restore(snapshot_id)
            ImmutableChain.append("HOST_FS", "ROLLBACK", snapshot_id, True, True,
                                   f"Rolled back to {snapshot_id}")
            return True
        except Exception as e:
            ImmutableChain.append("HOST_FS", "ROLLBACK_FAILED", snapshot_id, True, False,
                                   str(e)[:200])
            return False

    @classmethod
    def cleanup_temp(cls, operator_approved: bool = False,
                      max_age_hours: int = 24) -> CleanupResult:
        """Clean temp directory. Only files older than max_age_hours."""
        if not operator_approved:
            return CleanupResult(
                cleaned=False, target_path="", files_removed=0, bytes_freed=0,
                snapshot_id="",
                rationale="BLOCKED: Operator approval required for temp cleanup.",
            )

        tmp = HostPaths.temp()
        if not tmp.exists:
            return CleanupResult(
                cleaned=False, target_path=tmp.path, files_removed=0, bytes_freed=0,
                snapshot_id="",
                rationale="FAIL CLOSED: Temp path not found.",
            )

        cutoff = time.time() - (max_age_hours * 3600)
        removed = 0
        freed = 0

        for item in os.listdir(tmp.path):
            full = os.path.join(tmp.path, item)
            try:
                if os.path.isfile(full):
                    stat = os.stat(full)
                    if stat.st_mtime < cutoff:
                        size = stat.st_size
                        os.remove(full)
                        removed += 1
                        freed += size
            except (PermissionError, OSError):
                continue  # Skip locked files

        ImmutableChain.append("HOST_FS", "TEMP_CLEANUP", tmp.path, True, True,
                               f"Removed {removed} files, freed {freed} bytes")

        return CleanupResult(
            cleaned=True, target_path=tmp.path,
            files_removed=removed, bytes_freed=freed, snapshot_id="",
            rationale=f"CLEANED: {removed} files, {freed:,} bytes freed from {tmp.path}",
        )

    @classmethod
    def scan_directory(cls, path: str) -> dict[str, Any]:
        """Read-only scan. No mutations."""
        if not os.path.exists(path):
            return {"exists": False, "path": path}

        files = []
        total_size = 0
        for item in os.listdir(path):
            full = os.path.join(path, item)
            is_file = os.path.isfile(full)
            size = os.path.getsize(full) if is_file else 0
            total_size += size
            files.append({
                "name": item, "is_file": is_file, "size": size,
                "ext": os.path.splitext(item)[1].lower() if is_file else "",
            })

        return {
            "exists": True, "path": path,
            "total_items": len(files),
            "total_files": sum(1 for f in files if f["is_file"]),
            "total_dirs": sum(1 for f in files if not f["is_file"]),
            "total_size": total_size,
            "items": files,
        }
