"""基础 Agent 类"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from loguru import logger

from aether.core.llm.base import LLMProvider, Message


class BaseAgent(ABC):
    """所有 Agent 的基类"""

    name: str = "base_agent"
    description: str = ""
    system_prompt: str = ""

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm
        self.history: list[Message] = []

    async def think(self, user_input: str) -> str:
        """处理用户输入，返回响应"""
        messages = self._build_messages(user_input)
        logger.debug(f"[{self.name}] 思考中... 输入长度: {len(user_input)}")

        response = await self.llm.chat(messages)

        self.history.append(Message(role="user", content=user_input))
        self.history.append(Message(role="assistant", content=response.content))

        logger.debug(f"[{self.name}] 响应完成, Token: {response.usage.total_tokens}")
        return response.content

    def _build_messages(self, user_input: str) -> list[Message]:
        """构建消息列表"""
        messages: list[Message] = []
        if self.system_prompt:
            messages.append(Message(role="system", content=self.system_prompt))
        # 带上最近的历史（最多 20 条）
        messages.extend(self.history[-20:])
        messages.append(Message(role="user", content=user_input))
        return messages

    def reset(self) -> None:
        """清空对话历史"""
        self.history.clear()

    @abstractmethod
    async def execute(self, task: str, **kwargs: Any) -> str:
        """执行具体任务，子类必须实现"""
        ...
