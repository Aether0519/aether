"""LLM Provider 抽象接口"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class LLMResponse:
    content: str
    model: str
    usage: TokenUsage
    raw: Any = None


class LLMProvider(ABC):
    """LLM 供应商抽象基类，所有模型接入都实现这个接口"""

    @abstractmethod
    async def chat(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """发送对话请求，返回完整响应"""
        ...

    @abstractmethod
    def chat_stream(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """流式对话，逐 chunk 返回文本"""
        ...

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """文本补全（简化接口，内部调 chat）"""
        ...

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """计算 token 数"""
        ...
