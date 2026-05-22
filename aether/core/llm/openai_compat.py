"""通用 OpenAI 兼容 Provider（适用于 MiMo、DeepSeek、Qwen、GLM 等）"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import tiktoken
from loguru import logger

from aether.core.llm.base import LLMProvider, LLMResponse, Message, TokenUsage, ToolCall


def _message_to_dict(msg: Message) -> dict:
    """将 Message 转为 API 请求用的 dict"""
    d: dict[str, Any] = {"role": msg.role, "content": msg.content}
    if msg.tool_calls:
        d["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.name, "arguments": tc.arguments},
            }
            for tc in msg.tool_calls
        ]
    if msg.tool_call_id:
        d["tool_call_id"] = msg.tool_call_id
    return d


class OpenAICompatibleProvider(LLMProvider):
    """通用 OpenAI 兼容 API Provider"""

    def __init__(
        self,
        api_key: str,
        api_base: str,
        model: str,
        *,
        timeout: float = 120.0,
        max_retries: int = 3,
    ) -> None:
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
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
        tools: list[dict] | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [_message_to_dict(m) for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                client = await self._get_client()
                resp = await client.post("/chat/completions", json=payload)
                resp.raise_for_status()
                data = resp.json()
                return self._parse_response(data)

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

    def _parse_response(self, data: dict) -> LLMResponse:
        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content", "") or ""

        tool_calls = None
        raw_tool_calls = message.get("tool_calls")
        if raw_tool_calls:
            tool_calls = [
                ToolCall(
                    id=tc["id"],
                    name=tc["function"]["name"],
                    arguments=tc["function"]["arguments"],
                )
                for tc in raw_tool_calls
            ]

        usage_data = data.get("usage", {})
        usage = TokenUsage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )
        return LLMResponse(
            content=content,
            model=self.model,
            usage=usage,
            tool_calls=tool_calls,
            raw=data,
        )

    def chat_stream(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        tools: list[dict] | None = None,
    ) -> AsyncIterator[str]:
        return self._stream(messages, max_tokens=max_tokens, temperature=temperature, tools=tools)

    async def _stream(
        self,
        messages: list[Message],
        *,
        max_tokens: int,
        temperature: float,
        tools: list[dict] | None = None,
    ) -> AsyncIterator[str]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [_message_to_dict(m) for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools

        client = await self._get_client()
        async with client.stream("POST", "/chat/completions", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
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


async def test_provider_connection(api_key: str, api_base: str, model: str) -> dict:
    """测试 provider 连接是否正常，返回 {success, message, latency_ms}"""
    import time

    provider = OpenAICompatibleProvider(api_key, api_base, model)
    start = time.time()
    try:
        resp = await provider.complete("Hi", max_tokens=5)
        latency = int((time.time() - start) * 1000)
        return {"success": True, "message": f"连接成功 ({resp.model})", "latency_ms": latency}
    except Exception as e:
        latency = int((time.time() - start) * 1000)
        return {"success": False, "message": str(e), "latency_ms": latency}
    finally:
        await provider.close()
