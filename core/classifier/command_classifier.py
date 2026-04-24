"""
Ciel — Command Classifier

Rule-based keyword matcher for Phase 1.
Maps raw command strings to structured TaskPayloads.

No LLM. No ML. Pure deterministic keyword matching.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any

from api.schemas.request import CommandRequest
from api.schemas.task import TaskPayload
from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger("core.classifier")


class UnknownCommandError(Exception):
    """Raised when no classification rule matches the command."""

    def __init__(self, command: str) -> None:
        self.command = command
        super().__init__(f"Unknown command: '{command}'")


@dataclass(frozen=True)
class ClassificationRule:
    """A single rule mapping keyword patterns to a task blueprint."""

    patterns: tuple[str, ...]      # Regex patterns to match (immutable)
    intent: str                    # e.g., "organize_files"
    agent: str                     # e.g., "os"
    skill: str                     # e.g., "file_organizer"
    default_params: dict[str, Any] = field(default_factory=dict)

    def get_params(self) -> dict[str, Any]:
        """Return a deep copy of default_params to prevent mutation."""
        return copy.deepcopy(self.default_params)


class CommandClassifier:
    """
    Deterministic command classifier.

    Iterates through registered rules in order.
    First match wins. No ambiguity resolution needed in Phase 1.

    Extension point: Replace this class with an LLM-based classifier
    in Phase 2+ without changing the Executor or Agent contracts.
    """

    def __init__(self) -> None:
        self._rules: list[ClassificationRule] = []
        self._register_phase1_rules()

    def classify(self, request: CommandRequest) -> TaskPayload:
        """
        Match the raw command against registered rules.

        Args:
            request: Incoming CommandRequest.

        Returns:
            TaskPayload with intent, agent, skill, and params populated.

        Raises:
            UnknownCommandError: If no rule matches.
        """
        command = request.command.strip().lower()
        logger.info("classifying_command", command=command)

        for rule in self._rules:
            for pattern in rule.patterns:
                if re.search(pattern, command):
                    logger.info(
                        "command_classified",
                        intent=rule.intent,
                        agent=rule.agent,
                        skill=rule.skill,
                        pattern=pattern,
                    )
                    return TaskPayload(
                        request_id=request.request_id,
                        raw_command=request.command,
                        intent=rule.intent,
                        agent=rule.agent,
                        skill=rule.skill,
                        params=rule.get_params(),
                        confidence=1.0,
                    )

        logger.warning("command_not_classified", command=command)
        raise UnknownCommandError(request.command)

    def _register_phase1_rules(self) -> None:
        """Register all Phase 1 classification rules."""
        settings = get_settings()

        # Rule: Organize / Clean / Sort Downloads
        self._rules.append(
            ClassificationRule(
                patterns=(
                    r"\b(clean|organize|sort|tidy|arrange)\b.*\b(downloads?|files?)\b",
                    r"\b(downloads?|files?)\b.*\b(clean|organize|sort|tidy|arrange)\b",
                ),
                intent="organize_files",
                agent="os",
                skill="file_organizer",
                default_params={
                    "target_directory": settings.default_downloads_path,
                    "strategy": "by_type",
                },
            )
        )
