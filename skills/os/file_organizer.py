"""
Ciel — File Organizer Skill

Atomic skill: scans a target directory and organizes top-level files
into category subdirectories based on file extension.

Rules:
- Only top-level files are moved (no recursion).
- Category subdirectories are created only if matching files exist.
- Duplicate filenames get a timestamp suffix.
- Files are NEVER deleted — only moved.
"""

from __future__ import annotations

import asyncio
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config.constants import FILE_CATEGORIES
from skills.base_skill import BaseSkill


class FileOrganizerSkill(BaseSkill):
    """Organize files in a directory by extension type."""

    @property
    def name(self) -> str:
        return "file_organizer"

    def validate_params(self, params: dict[str, Any]) -> None:
        """
        Required params:
            target_directory (str): Path to the directory to organize.

        Optional params:
            strategy (str): "by_type" (default, only option in Phase 1).
        """
        target = params.get("target_directory")
        if not target:
            raise ValueError("Missing required param: 'target_directory'.")

        target_path = Path(target)
        if not target_path.exists():
            raise ValueError(f"Directory does not exist: '{target}'.")
        if not target_path.is_dir():
            raise ValueError(f"Path is not a directory: '{target}'.")

    async def _execute(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Scan top-level files, categorise by extension, move into subdirectories.

        Returns:
            {
                "files_moved": int,
                "categories": { "images": 5, "documents": 3, ... },
                "target_directory": str,
                "skipped": int,
                "message": str,
            }
        """
        target_dir = Path(params["target_directory"])
        strategy = params.get("strategy", "by_type")

        # Build reverse lookup: extension → category
        ext_to_category = self._build_extension_map()

        categories_count: dict[str, int] = {}
        files_moved = 0
        skipped = 0

        # Iterate only top-level files (not directories)
        for item in target_dir.iterdir():
            if not item.is_file():
                continue

            ext = item.suffix.lower()
            category = ext_to_category.get(ext, "other")

            # Create category subdirectory if needed
            category_dir = target_dir / category
            category_dir.mkdir(exist_ok=True)

            # Handle duplicate filenames
            dest = category_dir / item.name
            if dest.exists():
                dest = self._resolve_conflict(category_dir, item.name)

            try:
                # Run blocking I/O in a thread to avoid blocking the event loop
                await asyncio.to_thread(shutil.move, str(item), str(dest))
                categories_count[category] = categories_count.get(category, 0) + 1
                files_moved += 1
                self._logger.debug(
                    "file_moved",
                    file=item.name,
                    category=category,
                    dest=str(dest),
                )
            except (PermissionError, OSError) as e:
                self._logger.warning(
                    "file_move_failed",
                    file=item.name,
                    error=str(e),
                )
                skipped += 1

        # Build human-readable summary message
        message = self._build_message(files_moved, skipped, str(target_dir))

        return {
            "files_moved": files_moved,
            "categories": categories_count,
            "target_directory": str(target_dir),
            "skipped": skipped,
            "strategy": strategy,
            "message": message,
        }

    @staticmethod
    def _build_message(moved: int, skipped: int, directory: str) -> str:
        """Generate a human-readable summary of the operation."""
        if moved == 0 and skipped == 0:
            return f"No files found to organize in {directory}."
        parts = [f"Organized {moved} file(s) in {directory} by type."]
        if skipped > 0:
            parts.append(f" Skipped {skipped} file(s) due to errors.")
        return "".join(parts)

    @staticmethod
    def _build_extension_map() -> dict[str, str]:
        """Build a flat { ".jpg": "images", ".pdf": "documents", ... } map."""
        ext_map: dict[str, str] = {}
        for category, extensions in FILE_CATEGORIES.items():
            for ext in extensions:
                ext_map[ext] = category
        return ext_map

    @staticmethod
    def _resolve_conflict(directory: Path, filename: str) -> Path:
        """
        Generate a unique filename by appending a UTC timestamp.

        Example: report.pdf → report_20260416093000.pdf
        """
        stem = Path(filename).stem
        suffix = Path(filename).suffix
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        new_name = f"{stem}_{timestamp}{suffix}"
        dest = directory / new_name

        # Extremely unlikely but handle: timestamp collision
        counter = 1
        while dest.exists():
            new_name = f"{stem}_{timestamp}_{counter}{suffix}"
            dest = directory / new_name
            counter += 1

        return dest
