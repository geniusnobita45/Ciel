"""
Ciel — Agent Registry

Central lookup for all registered agents.
The executor resolves agents by name via this registry.
"""

from __future__ import annotations

from agents.base_agent import BaseAgent
from utils.logger import get_logger

logger = get_logger("agents.registry")


class AgentNotFoundError(Exception):
    """Raised when an agent name is not in the registry."""

    def __init__(self, agent_name: str) -> None:
        self.agent_name = agent_name
        super().__init__(f"Agent '{agent_name}' not found in registry.")


class AgentRegistry:
    """Thread-safe agent registry. Register once at startup."""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        """Register an agent instance by its name."""
        if agent.name in self._agents:
            logger.warning("agent_already_registered", agent=agent.name)
        self._agents[agent.name] = agent
        logger.info("agent_registered", agent=agent.name)

    def get(self, name: str) -> BaseAgent:
        """
        Retrieve an agent by name.

        Raises:
            AgentNotFoundError: If the agent is not registered.
        """
        agent = self._agents.get(name)
        if agent is None:
            raise AgentNotFoundError(name)
        return agent

    def list_agents(self) -> list[str]:
        """Return all registered agent names."""
        return list(self._agents.keys())
