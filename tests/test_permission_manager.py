"""
Tests — Permission Manager

Safety validation tests.
"""

from __future__ import annotations

import pytest

from api.schemas.task import TaskPayload
from safety.permission_manager import PermissionDeniedError, PermissionManager


@pytest.fixture
def pm() -> PermissionManager:
    return PermissionManager()


class TestPermissionManager:
    """Tests for the safety layer."""

    def test_allows_safe_path(self, pm: PermissionManager, tmp_downloads):
        """Valid, non-blocked path should pass."""
        task = TaskPayload(
            request_id="safety-001",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": str(tmp_downloads)},
        )
        # Should not raise
        pm.validate(task)

    def test_blocks_system_path(self, pm: PermissionManager):
        """System-critical paths must be blocked."""
        task = TaskPayload(
            request_id="safety-002",
            raw_command="clean system",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": "C:/Windows/System32"},
        )
        with pytest.raises(PermissionDeniedError):
            pm.validate(task)

    def test_blocks_program_files(self, pm: PermissionManager):
        """Program Files must be blocked."""
        task = TaskPayload(
            request_id="safety-003",
            raw_command="clean programs",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": "C:/Program Files/SomeApp"},
        )
        with pytest.raises(PermissionDeniedError):
            pm.validate(task)

    def test_blocks_path_traversal(self, pm: PermissionManager):
        """Path traversal sequences (..) must be rejected."""
        task = TaskPayload(
            request_id="safety-004",
            raw_command="clean downloads",
            intent="organize_files",
            agent="os",
            skill="file_organizer",
            params={"target_directory": "C:/Users/../Windows/System32"},
        )
        with pytest.raises(PermissionDeniedError):
            pm.validate(task)

    def test_blocks_dangerous_operations(self, pm: PermissionManager):
        """Blocked skill names must be rejected."""
        task = TaskPayload(
            request_id="safety-005",
            raw_command="delete everything",
            intent="delete_all",
            agent="os",
            skill="delete_recursive",
            params={"target_directory": "C:/Users/test"},
        )
        with pytest.raises(PermissionDeniedError):
            pm.validate(task)
