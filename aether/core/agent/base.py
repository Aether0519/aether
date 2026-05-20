"""基础 Agent 类"""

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


class BaseAgent(ABC):
    """所有 Agent 的基类"""

    name: str = "base_agent"
    description: str = ""
    system_prompt: str = ""
    max_history: int = 20  # 短期记忆：最近 N 条对话

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm
        self.history: list[Message] = []
        self._session_id: str = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._db_path: Path = AETHER_HOME / "data" / "db" / "conversations.db"

    # === 对话 ===

    async def think(self, user_input: str) -> str:
        """处理用户输入，返回完整响应"""
        messages = self._build_messages(user_input)
        logger.debug(f"[{self.name}] 思考中... 输入长度: {len(user_input)}")

        response = await self.llm.chat(messages)

        self._append_history("user", user_input)
        self._append_history("assistant", response.content)

        token_tracker.record(
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
            agent_name=self.name,
            model=response.model,
        )

        logger.debug(f"[{self.name}] 响应完成, Token: {response.usage.total_tokens}")
        return response.content

    async def think_stream(self, user_input: str) -> AsyncIterator[str]:
        """流式处理用户输入，逐 chunk 返回"""
        messages = self._build_messages(user_input)
        logger.debug(f"[{self.name}] 流式思考中... 输入长度: {len(user_input)}")

        full_response = ""
        async for chunk in self.llm.chat_stream(messages):
            full_response += chunk
            yield chunk

        self._append_history("user", user_input)
        self._append_history("assistant", full_response)

        # 流式完成后记录 token（估算）
        prompt_tokens = self.llm.count_tokens("".join(m.content for m in messages))
        completion_tokens = self.llm.count_tokens(full_response)
        token_tracker.record(
            prompt_tokens,
            completion_tokens,
            agent_name=self.name,
        )

        logger.debug(f"[{self.name}] 流式响应完成, 估算 Token: {prompt_tokens + completion_tokens}")

    # === 记忆管理 ===

    def _build_messages(self, user_input: str) -> list[Message]:
        """构建消息列表：system prompt + 最近历史 + 当前输入"""
        messages: list[Message] = []
        if self.system_prompt:
            messages.append(Message(role="system", content=self.system_prompt))
        messages.extend(self.history[-self.max_history:])
        messages.append(Message(role="user", content=user_input))
        return messages

    def _append_history(self, role: str, content: str) -> None:
        """追加到对话历史"""
        self.history.append(Message(role=role, content=content))
        # 异步持久化（不阻塞）
        self._persist_message(role, content)

    def _persist_message(self, role: str, content: str) -> None:
        """持久化对话到 SQLite"""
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
        """从 SQLite 加载历史对话"""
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
        """清空对话历史"""
        self.history.clear()
        self._session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    # === 子类必须实现 ===

    @abstractmethod
    async def execute(self, task: str, **kwargs: Any) -> str:
        """执行具体任务"""
        ...
