"""
Ciel — Skill Registry

Central lookup for all registered skills.
Skills register themselves; the executor and agents resolve by name.
"""

from __future__ import annotations

from skills.base_skill import BaseSkill
from utils.logger import get_logger

logger = get_logger("skills.registry")


class SkillNotFoundError(Exception):
    """Raised when a skill name is not in the registry."""

    def __init__(self, skill_name: str) -> None:
        self.skill_name = skill_name
        super().__init__(f"Skill '{skill_name}' not found in registry.")


class SkillRegistry:
    """Thread-safe skill registry. Register once at startup."""

    def __init__(self) -> None:
        self._skills: dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill) -> None:
        """Register a skill instance by its name."""
        if skill.name in self._skills:
            logger.warning("skill_already_registered", skill=skill.name)
        self._skills[skill.name] = skill
        logger.info("skill_registered", skill=skill.name)

    def get(self, name: str) -> BaseSkill:
        """
        Retrieve a skill by name.

        Raises:
            SkillNotFoundError: If the skill is not registered.
        """
        skill = self._skills.get(name)
        if skill is None:
            raise SkillNotFoundError(name)
        return skill

    def list_skills(self) -> list[str]:
        """Return all registered skill names."""
        return list(self._skills.keys())
