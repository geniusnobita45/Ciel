"""
Ciel — Task Decomposer

Rule-based multi-intent splitter.
Splits compound commands at natural-language conjunctions
into atomic sub-commands for individual classification.

No LLM. No ML. Deterministic regex splitting.
"""

from __future__ import annotations

import re

from utils.logger import get_logger

logger = get_logger("core.planner.decomposer")

# Conjunction patterns that indicate multi-step intent.
# Order matters: longer patterns must come first to prevent partial matches.
_CONJUNCTION_PATTERN = re.compile(
    r"\s+(?:and\s+then|after\s+that|and\s+also|and\s+then\s+also"
    r"|then|and|also|plus)\s+",
    re.IGNORECASE,
)


class TaskDecomposer:
    """
    Splits compound natural-language commands into atomic sub-commands.

    Examples:
        "clean downloads"
            → ["clean downloads"]

        "clean downloads and backup project"
            → ["clean downloads", "backup project"]

        "sort files then summarize results"
            → ["sort files", "summarize results"]

        "organize downloads and then remove duplicates and backup"
            → ["organize downloads", "remove duplicates", "backup"]
    """

    def decompose(self, command: str) -> list[str]:
        """
        Split a compound command into atomic sub-commands.

        Args:
            command: Raw command string from the user.

        Returns:
            List of trimmed, non-empty sub-command strings.
            Always returns at least one element for non-empty input.
        """
        cleaned = command.strip()
        if not cleaned:
            return []

        parts = _CONJUNCTION_PATTERN.split(cleaned)

        # Filter empty strings and strip whitespace
        sub_commands = [p.strip() for p in parts if p.strip()]

        if not sub_commands:
            return [cleaned]

        logger.info(
            "command_decomposed",
            original=cleaned,
            sub_commands=sub_commands,
            step_count=len(sub_commands),
        )

        return sub_commands
