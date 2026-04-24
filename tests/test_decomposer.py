"""
Ciel — Task Decomposer Tests

Verifies deterministic multi-intent splitting.
"""

from __future__ import annotations

import pytest

from core.planner.task_decomposer import TaskDecomposer


class TestTaskDecomposer:
    """Tests for the rule-based task decomposer."""

    @pytest.fixture(autouse=True)
    def setup(self):
        self.decomposer = TaskDecomposer()

    # ── Single commands ──────────────────────────────────────

    def test_single_command_unchanged(self):
        result = self.decomposer.decompose("clean downloads")
        assert result == ["clean downloads"]

    def test_single_command_with_whitespace(self):
        result = self.decomposer.decompose("  clean downloads  ")
        assert result == ["clean downloads"]

    # ── Conjunction: "and" ───────────────────────────────────

    def test_and_conjunction(self):
        result = self.decomposer.decompose(
            "clean downloads and backup project"
        )
        assert result == ["clean downloads", "backup project"]

    def test_and_then_conjunction(self):
        result = self.decomposer.decompose(
            "clean downloads and then backup project"
        )
        assert result == ["clean downloads", "backup project"]

    # ── Conjunction: "then" ──────────────────────────────────

    def test_then_conjunction(self):
        result = self.decomposer.decompose(
            "sort files then summarize results"
        )
        assert result == ["sort files", "summarize results"]

    # ── Conjunction: "also" / "plus" ─────────────────────────

    def test_also_conjunction(self):
        result = self.decomposer.decompose(
            "clean downloads also organize desktop"
        )
        assert result == ["clean downloads", "organize desktop"]

    def test_plus_conjunction(self):
        result = self.decomposer.decompose(
            "clean downloads plus backup files"
        )
        assert result == ["clean downloads", "backup files"]

    # ── Multiple conjunctions ────────────────────────────────

    def test_three_way_split(self):
        result = self.decomposer.decompose(
            "clean downloads and backup project and sort files"
        )
        assert result == ["clean downloads", "backup project", "sort files"]

    def test_mixed_conjunctions(self):
        result = self.decomposer.decompose(
            "organize files then backup project and clean temp"
        )
        assert len(result) == 3
        assert result[0] == "organize files"

    # ── Edge cases ───────────────────────────────────────────

    def test_empty_string(self):
        result = self.decomposer.decompose("")
        assert result == []

    def test_whitespace_only(self):
        result = self.decomposer.decompose("   ")
        assert result == []

    def test_case_insensitive_conjunctions(self):
        result = self.decomposer.decompose(
            "clean downloads AND backup project"
        )
        assert result == ["clean downloads", "backup project"]

    def test_after_that_conjunction(self):
        result = self.decomposer.decompose(
            "clean downloads after that backup project"
        )
        assert result == ["clean downloads", "backup project"]

    # ── Determinism ──────────────────────────────────────────

    def test_deterministic_output(self):
        """Same input must always produce same output."""
        cmd = "clean downloads and backup project then sort files"
        r1 = self.decomposer.decompose(cmd)
        r2 = self.decomposer.decompose(cmd)
        assert r1 == r2

    def test_and_inside_word_not_split(self):
        """'and' inside a word like 'android' must not cause a split."""
        result = self.decomposer.decompose("organize android downloads")
        # 'and' is only matched when surrounded by whitespace
        assert result == ["organize android downloads"]
