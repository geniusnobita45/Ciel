"""
Tests — File Organizer Skill

Unit tests for the atomic file organization skill.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from config.constants import TaskStatus
from skills.os.file_organizer import FileOrganizerSkill


@pytest.fixture
def skill() -> FileOrganizerSkill:
    return FileOrganizerSkill()


class TestFileOrganizerSkill:
    """Tests for FileOrganizerSkill."""

    async def test_organizes_files_by_type(
        self, skill: FileOrganizerSkill, tmp_downloads: Path
    ):
        """Happy path: files are sorted into correct category directories."""
        result = await skill.run({"target_directory": str(tmp_downloads)})

        assert result.status == TaskStatus.SUCCESS
        assert result.data["files_moved"] == 9  # 9 sample files
        assert result.data["skipped"] == 0

        # Check categories
        cats = result.data["categories"]
        assert cats.get("images") == 1      # photo.jpg
        assert cats.get("documents") == 2   # report.pdf, readme.txt
        assert cats.get("videos") == 1      # video.mp4
        assert cats.get("audio") == 1       # song.mp3
        assert cats.get("archives") == 1    # archive.zip
        assert cats.get("code") == 1        # script.py
        assert cats.get("executables") == 1 # installer.exe
        assert cats.get("other") == 1       # mystery.xyz

        # Verify files actually moved
        assert (tmp_downloads / "images" / "photo.jpg").exists()
        assert (tmp_downloads / "documents" / "report.pdf").exists()
        assert (tmp_downloads / "videos" / "video.mp4").exists()

    async def test_generates_human_readable_message(
        self, skill: FileOrganizerSkill, tmp_downloads: Path
    ):
        """The skill result includes a meaningful message."""
        result = await skill.run({"target_directory": str(tmp_downloads)})

        assert result.status == TaskStatus.SUCCESS
        assert "Organized 9 file(s)" in result.message
        assert str(tmp_downloads) in result.message

    async def test_empty_directory(
        self, skill: FileOrganizerSkill, empty_downloads: Path
    ):
        """Empty directory returns success with zero files moved."""
        result = await skill.run({"target_directory": str(empty_downloads)})

        assert result.status == TaskStatus.SUCCESS
        assert result.data["files_moved"] == 0
        assert result.data["categories"] == {}
        assert "No files found" in result.message

    async def test_missing_param(self, skill: FileOrganizerSkill):
        """Missing target_directory returns error in SkillResult."""
        result = await skill.run({})

        assert result.status == TaskStatus.ERROR
        assert "target_directory" in result.error

    async def test_nonexistent_directory(self, skill: FileOrganizerSkill):
        """Non-existent directory returns error in SkillResult."""
        result = await skill.run(
            {"target_directory": "C:/NonExistent/FakeDir"}
        )

        assert result.status == TaskStatus.ERROR
        assert "does not exist" in result.error

    async def test_duplicate_filename_handling(
        self, skill: FileOrganizerSkill, tmp_downloads: Path
    ):
        """Duplicate files get a timestamp suffix instead of overwriting."""
        # Create the category dir and a pre-existing file
        images_dir = tmp_downloads / "images"
        images_dir.mkdir()
        (images_dir / "photo.jpg").write_bytes(b"existing image")

        result = await skill.run({"target_directory": str(tmp_downloads)})

        assert result.status == TaskStatus.SUCCESS
        # The original photo.jpg should still be there
        assert (images_dir / "photo.jpg").exists()
        # The moved file should have a timestamp suffix
        moved_files = list(images_dir.glob("photo_*.jpg"))
        assert len(moved_files) == 1

    async def test_skips_subdirectories(
        self, skill: FileOrganizerSkill, tmp_downloads: Path
    ):
        """Subdirectories inside target are NOT moved."""
        subdir = tmp_downloads / "existing_subdir"
        subdir.mkdir()
        (subdir / "nested.txt").write_bytes(b"nested file")

        result = await skill.run({"target_directory": str(tmp_downloads)})

        assert result.status == TaskStatus.SUCCESS
        # The subdirectory should remain untouched
        assert subdir.exists()
        assert (subdir / "nested.txt").exists()
