"""
Ciel — Permission Manager

Validates tasks against safety rules BEFORE execution.
This is the gatekeeper — nothing runs without passing through here.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from config.constants import BLOCKED_OPERATIONS, BLOCKED_PATHS
from utils.logger import get_logger

if TYPE_CHECKING:
    from api.schemas.task import TaskPayload

logger = get_logger("safety.permission_manager")


class PermissionDeniedError(Exception):
    """Raised when a task violates safety rules."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class PermissionManager:
    """
    Validates task payloads against safety rules.

    Checks performed:
    1. Target directory is not in BLOCKED_PATHS
    2. Skill name is not in BLOCKED_OPERATIONS
    3. No path-traversal sequences in params (resolve-then-compare)
    """

    def __init__(
        self,
        blocked_paths: list[str] | None = None,
        blocked_operations: list[str] | None = None,
    ) -> None:
        self._blocked_paths = [
            Path(p).resolve() for p in (blocked_paths or BLOCKED_PATHS)
        ]
        self._blocked_operations = blocked_operations or BLOCKED_OPERATIONS

    def validate(self, task: TaskPayload) -> None:
        """
        Run all safety checks on a TaskPayload.

        Args:
            task: A TaskPayload instance.

        Raises:
            PermissionDeniedError: If any safety rule is violated.
        """
        self._check_blocked_operations(task.skill)
        self._check_path_traversal(task.params)
        self._check_blocked_paths(task.params)

        logger.info(
            "permission_check_passed",
            task_id=task.task_id,
            request_id=task.request_id,
            skill=task.skill,
        )

    def _check_blocked_operations(self, skill: str) -> None:
        """Reject skills that are in the blocked operations list."""
        if skill in self._blocked_operations:
            msg = f"Operation '{skill}' is blocked by safety policy."
            logger.warning("blocked_operation", skill=skill)
            raise PermissionDeniedError(msg)

    def _check_path_traversal(self, params: dict) -> None:
        """
        Reject params containing path traversal.

        Uses resolve-then-compare: if the resolved absolute path differs
        from the naively-joined absolute path, traversal has occurred.
        This avoids false positives on legitimate directory names
        that happen to contain '..' as a substring.
        """
        path_keys = ("target_directory", "source_directory", "path", "directory")

        for key in path_keys:
            value = params.get(key)
            if value is None:
                continue

            original = Path(value).absolute()
            resolved = Path(value).resolve()

            if original != resolved:
                msg = (
                    f"Path traversal detected in param '{key}': "
                    f"original '{original}' resolves to '{resolved}'."
                )
                logger.warning(
                    "path_traversal_detected",
                    param=key,
                    original=str(original),
                    resolved=str(resolved),
                )
                raise PermissionDeniedError(msg)

    def _check_blocked_paths(self, params: dict) -> None:
        """Reject params whose path values resolve to blocked directories."""
        path_keys = ("target_directory", "source_directory", "path", "directory")

        for key in path_keys:
            value = params.get(key)
            if value is None:
                continue

            resolved = Path(value).resolve()

            for blocked in self._blocked_paths:
                # Check if the resolved path IS the blocked path
                # or is a child of it.
                try:
                    resolved.relative_to(blocked)
                    msg = (
                        f"Access denied: '{value}' resolves to or is inside "
                        f"blocked path '{blocked}'."
                    )
                    logger.warning(
                        "blocked_path_access",
                        param=key,
                        resolved=str(resolved),
                        blocked=str(blocked),
                    )
                    raise PermissionDeniedError(msg)
                except ValueError:
                    # Not a child of this blocked path — OK
                    continue
