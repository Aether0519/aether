"""MiMo API 实现"""

from __future__ import annotations

import httpx
import tiktoken

from aether.config import settings
from aether.core.llm.base import LLMProvider, LLMResponse, Message, TokenUsage


class MiMoProvider(LLMProvider):
    """MiMo-V2.5 官方 API（OpenAI 兼容格式）"""

    def __init__(self) -> None:
        self.api_key = settings.mimo_api_key
        self.api_base = settings.mimo_api_base
        self.model = settings.mimo_model
        self._client = httpx.AsyncClient(
            base_url=self.api_base,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=120.0,
        )

    async def chat(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        resp = await self._client.post("/chat/completions", json=payload)
        resp.raise_for_status()
        data = resp.json()

        content = data["choices"][0]["message"]["content"]
        usage_data = data.get("usage", {})
        usage = TokenUsage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )
        return LLMResponse(content=content, model=self.model, usage=usage, raw=data)

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        return await self.chat(
            [Message(role="user", content=prompt)],
            max_tokens=max_tokens,
            temperature=temperature,
        )

    def count_tokens(self, text: str) -> int:
        try:
            enc = tiktoken.encoding_for_model("gpt-4")
        except KeyError:
            enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))

    async def close(self) -> None:
        await self._client.aclose()
