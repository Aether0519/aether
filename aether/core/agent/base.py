"""基础 Agent 类 — 支持 Prompt 驱动的工具调用"""

from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from aether.config import AETHER_HOME
from aether.core.llm.base import LLMProvider, Message
from aether.core.llm.token import token_tracker
from aether.core.agent.tools import ToolDefinition, ToolExecutor, ToolRegistry

MAX_TOOL_ROUNDS = 3


class BaseAgent(ABC):
    """所有 Agent 的基类"""

    name: str = "base_agent"
    description: str = ""
    system_prompt: str = ""
    max_history: int = 20

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm
        self.history: list[Message] = []
        self._session_id: str = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._db_path: Path = AETHER_HOME / "data" / "db" / "conversations.db"
        self._tool_registry = ToolRegistry()
        self._tool_executor = ToolExecutor(self._tool_registry)

    # === 工具注册 ===

    def register_tool(self, tool: ToolDefinition) -> None:
        self._tool_registry.register(tool)

    def register_tools(self, tools: list[ToolDefinition]) -> None:
        for tool in tools:
            self.register_tool(tool)

    @property
    def has_tools(self) -> bool:
        return self._tool_registry.has_tools()

    # === 对话（纯文本，不触发工具） ===

    async def think(self, user_input: str) -> str:
        """处理用户输入，返回完整响应（不触发工具）"""
        messages = self._build_messages(user_input)
        logger.debug(f"[{self.name}] 思考中... 输入长度: {len(user_input)}")

        response = await self.llm.chat(messages)
        self._record_usage(response)

        self._append_history("user", user_input)
        self._append_history("assistant", response.content)
        return response.content

    async def think_stream(self, user_input: str) -> AsyncIterator[str]:
        """流式处理用户输入（不触发工具）"""
        messages = self._build_messages(user_input)
        logger.debug(f"[{self.name}] 流式思考中... 输入长度: {len(user_input)}")

        full_response = ""
        async for chunk in self.llm.chat_stream(messages):
            full_response += chunk
            yield chunk

        self._append_history("user", user_input)
        self._append_history("assistant", full_response)
        self._estimate_usage(messages, full_response)

    # === 带工具调用的对话 ===

    async def think_with_tools(self, user_input: str) -> str:
        """处理用户输入，支持自动工具调用循环"""
        messages = self._build_messages_with_tools(user_input)

        for round_num in range(MAX_TOOL_ROUNDS):
            logger.debug(f"[{self.name}] 工具调用轮次 {round_num + 1}")

            response = await self.llm.chat(messages)
            self._record_usage(response)
            content = response.content

            # 解析工具调用
            tool_call = self._tool_executor.parse_tool_call(content)
            if not tool_call:
                # 没有工具调用，返回最终回答
                self._append_history("user", user_input)
                self._append_history("assistant", content)
                return content

            # 有工具调用，执行工具
            logger.info(f"[{self.name}] 检测到工具调用: {tool_call.name}")
            result = await self._tool_executor.execute(tool_call)

            # 把工具调用和结果注入消息上下文
            messages.append(Message(role="assistant", content=content))
            messages.append(Message(role="user", content=(
                f"工具 {tool_call.name} 返回结果:\n{result.output}\n\n"
                "请根据工具返回的结果继续回答用户的问题。"
            )))

        # 超过最大轮次
        self._append_history("user", user_input)
        self._append_history("assistant", response.content)
        return response.content

    async def think_stream_with_tools(self, user_input: str) -> AsyncIterator[str]:
        """带工具调用的流式对话"""
        messages = self._build_messages_with_tools(user_input)

        for round_num in range(MAX_TOOL_ROUNDS):
            # 非流式调用（检测工具调用）
            response = await self.llm.chat(messages)
            self._record_usage(response)
            content = response.content

            tool_call = self._tool_executor.parse_tool_call(content)
            if not tool_call:
                # 没有工具调用，说明是最终回答
                # 如果是第一轮且没有工具调用，直接流式重新生成
                if round_num == 0:
                    # 流式重新生成
                    full_response = ""
                    async for chunk in self.llm.chat_stream(messages):
                        full_response += chunk
                        yield chunk
                    self._append_history("user", user_input)
                    self._append_history("assistant", full_response)
                    self._estimate_usage(messages, full_response)
                    return

                # 后续轮次，直接输出
                yield content
                self._append_history("user", user_input)
                self._append_history("assistant", content)
                return

            # 有工具调用
            logger.info(f"[{self.name}] 检测到工具调用: {tool_call.name}")
            result = await self._tool_executor.execute(tool_call)

            messages.append(Message(role="assistant", content=content))
            messages.append(Message(role="user", content=(
                f"工具 {tool_call.name} 返回结果:\n{result.output}\n\n"
                "请根据工具返回的结果继续回答用户的问题。"
            )))

        # 超过最大轮次，流式输出最终回答
        full_response = ""
        async for chunk in self.llm.chat_stream(messages):
            full_response += chunk
            yield chunk
        self._append_history("user", user_input)
        self._append_history("assistant", full_response)

    # === 消息构建 ===

    def _build_messages(self, user_input: str) -> list[Message]:
        """构建消息列表（不含工具描述）"""
        messages: list[Message] = []
        if self.system_prompt:
            messages.append(Message(role="system", content=self.system_prompt))
        messages.extend(self.history[-self.max_history:])
        messages.append(Message(role="user", content=user_input))
        return messages

    def _build_messages_with_tools(self, user_input: str) -> list[Message]:
        """构建消息列表（含工具描述）"""
        system_parts: list[str] = []
        if self.system_prompt:
            system_parts.append(self.system_prompt)

        tools_prompt = self._tool_registry.to_tools_prompt()
        if tools_prompt:
            system_parts.append(tools_prompt)

        combined_system = "\n\n".join(system_parts)
        messages: list[Message] = []
        if combined_system:
            messages.append(Message(role="system", content=combined_system))
        messages.extend(self.history[-self.max_history:])
        messages.append(Message(role="user", content=user_input))
        return messages

    # === 记录 ===

    def _record_usage(self, response) -> None:
        token_tracker.record(
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
            agent_name=self.name,
            model=response.model,
        )

    def _estimate_usage(self, messages: list[Message], output: str) -> None:
        prompt_tokens = self.llm.count_tokens("".join(m.content for m in messages))
        completion_tokens = self.llm.count_tokens(output)
        token_tracker.record(prompt_tokens, completion_tokens, agent_name=self.name)

    # === 记忆管理 ===

    def _append_history(self, role: str, content: str) -> None:
        self.history.append(Message(role=role, content=content))
        self._persist_message(role, content)

    def _persist_message(self, role: str, content: str) -> None:
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self._db_path)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    agent_name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute(
                "INSERT INTO conversations (session_id, agent_name, role, content) VALUES (?, ?, ?, ?)",
                (self._session_id, self.name, role, content),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning(f"对话持久化失败: {e}")

    def load_history(self, session_id: str | None = None, limit: int = 50) -> list[Message]:
        sid = session_id or self._session_id
        try:
            conn = sqlite3.connect(self._db_path)
            rows = conn.execute(
                "SELECT role, content FROM conversations WHERE session_id = ? AND agent_name = ? ORDER BY id DESC LIMIT ?",
                (sid, self.name, limit),
            ).fetchall()
            conn.close()
            return [Message(role=r[0], content=r[1]) for r in reversed(rows)]
        except Exception:
            return []

    def reset(self) -> None:
        self.history.clear()
        self._session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    @abstractmethod
    async def execute(self, task: str, **kwargs: Any) -> str:
        ...
