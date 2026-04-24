"""
Tests — Command Classifier

Tests for rule-based command classification.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from api.schemas.request import CommandRequest
from core.classifier.command_classifier import CommandClassifier, UnknownCommandError


class TestCommandClassifier:
    """Tests for the keyword-based classifier."""

    def test_clean_downloads(self, classifier: CommandClassifier):
        """'clean downloads' maps to file_organizer."""
        request = CommandRequest(command="clean downloads")
        task = classifier.classify(request)

        assert task.intent == "organize_files"
        assert task.agent == "os"
        assert task.skill == "file_organizer"
        assert task.confidence == 1.0
        assert "target_directory" in task.params

    def test_organize_downloads(self, classifier: CommandClassifier):
        """'organize downloads' also maps to file_organizer."""
        request = CommandRequest(command="organize my downloads")
        task = classifier.classify(request)

        assert task.intent == "organize_files"
        assert task.skill == "file_organizer"

    def test_sort_files(self, classifier: CommandClassifier):
        """'sort files' also matches."""
        request = CommandRequest(command="sort my files")
        task = classifier.classify(request)

        assert task.intent == "organize_files"

    def test_tidy_downloads(self, classifier: CommandClassifier):
        """'tidy downloads' also matches."""
        request = CommandRequest(command="tidy up downloads")
        task = classifier.classify(request)

        assert task.intent == "organize_files"

    def test_unknown_command_raises(self, classifier: CommandClassifier):
        """Unrecognised command raises UnknownCommandError."""
        request = CommandRequest(command="hack the pentagon")
        with pytest.raises(UnknownCommandError):
            classifier.classify(request)

    def test_case_insensitive(self, classifier: CommandClassifier):
        """Commands should be case-insensitive."""
        request = CommandRequest(command="CLEAN DOWNLOADS")
        task = classifier.classify(request)

        assert task.intent == "organize_files"
