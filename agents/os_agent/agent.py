"""
Ciel — OS Agent

Thin wrapper agent for operating-system-level skills.
Delegates all work to skills in the 'os' category.
"""

from __future__ import annotations

from agents.base_agent import BaseAgent
from skills.registry import SkillRegistry


class OSAgent(BaseAgent):
    """
    Agent responsible for OS-level operations:
    file management, process management, system monitoring, etc.

    Phase 1: Only supports 'file_organizer'.
    """

    def __init__(self, skill_registry: SkillRegistry) -> None:
        super().__init__(skill_registry)

    @property
    def name(self) -> str:
        return "os"

    @property
    def supported_skills(self) -> list[str]:
        return ["file_organizer"]
