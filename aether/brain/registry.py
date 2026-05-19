"""子 Agent 注册与发现"""

from __future__ import annotations

from typing import Any

from loguru import logger

from aether.core.agent.base import BaseAgent


class AgentRegistry:
    """Agent 注册中心"""

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        self._agents[agent.name] = agent
        logger.info(f"Agent 注册: {agent.name} - {agent.description}")

    def get(self, name: str) -> BaseAgent | None:
        return self._agents.get(name)

    def list_agents(self) -> list[dict[str, str]]:
        return [
            {"name": a.name, "description": a.description}
            for a in self._agents.values()
        ]


# 全局注册中心
agent_registry = AgentRegistry()
