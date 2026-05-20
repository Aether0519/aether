"""MiMo API 实现（OpenAI 兼容格式）"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx
import tiktoken
from loguru import logger

from aether.config import settings
from aether.core.llm.base import LLMProvider, LLMResponse, Message, TokenUsage


class MiMoProvider(LLMProvider):
    """MiMo-V2.5 官方 API（OpenAI Chat Completions 兼容）"""

    def __init__(self) -> None:
        self.api_key = settings.mimo_api_key
        self.api_base = settings.mimo_api_base
        self.model = settings.mimo_model
        self.timeout = settings.llm.request_timeout
        self.max_retries = settings.llm.max_retries
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.api_base,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=httpx.Timeout(self.timeout, connect=10.0),
            )
        return self._client

    async def chat(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """发送对话请求，返回完整响应"""
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }

        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                client = await self._get_client()
                resp = await client.post("/chat/completions", json=payload)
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

            except httpx.HTTPStatusError as e:
                last_error = e
                if e.response.status_code == 429:
                    wait = 2 ** attempt
                    logger.warning(f"Rate limited, retrying in {wait}s (attempt {attempt + 1})")
                    import asyncio
                    await asyncio.sleep(wait)
                    continue
                raise
            except (httpx.ConnectError, httpx.ReadTimeout) as e:
                last_error = e
                wait = 2 ** attempt
                logger.warning(f"连接失败: {e}, 重试 {attempt + 1}/{self.max_retries}")
                import asyncio
                await asyncio.sleep(wait)
                continue

        raise last_error  # type: ignore[misc]

    def chat_stream(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """流式对话，逐 chunk 返回文本"""
        return self._stream(messages, max_tokens=max_tokens, temperature=temperature)

    async def _stream(
        self,
        messages: list[Message],
        *,
        max_tokens: int,
        temperature: float,
    ) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
        }

        client = await self._get_client()
        async with client.stream("POST", "/chat/completions", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]  # 去掉 "data: " 前缀
                if data_str.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    delta = chunk["choices"][0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield content
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue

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
        if self._client and not self._client.is_closed:
            await self._client.aclose()
