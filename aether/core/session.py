"""会话管理 — 持久化对话历史，支持恢复/列表/删除"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from loguru import logger

from aether.config import AETHER_HOME

DB_PATH = AETHER_HOME / "data" / "db" / "conversations.db"


@dataclass
class SessionInfo:
    """会话摘要"""
    session_id: str
    agent_name: str
    message_count: int
    first_message: str  # 首条用户消息（截断）
    last_message_at: str
    created_at: str


class SessionManager:
    """会话管理器"""

    def __init__(self, db_path: Path | None = None):
        self._db_path = db_path or DB_PATH
        self._ensure_db()

    def _ensure_db(self) -> None:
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
        conn.commit()
        conn.close()

    def list_sessions(self, agent_name: str | None = None, limit: int = 20) -> list[SessionInfo]:
        """列出最近的会话"""
        conn = sqlite3.connect(self._db_path)
        if agent_name:
            rows = conn.execute("""
                SELECT session_id, agent_name, COUNT(*) as msg_count,
                       MIN(CASE WHEN role='user' THEN content END) as first_msg,
                       MAX(created_at) as last_at, MIN(created_at) as created_at
                FROM conversations
                WHERE agent_name = ?
                GROUP BY session_id, agent_name
                ORDER BY last_at DESC
                LIMIT ?
            """, (agent_name, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT session_id, agent_name, COUNT(*) as msg_count,
                       MIN(CASE WHEN role='user' THEN content END) as first_msg,
                       MAX(created_at) as last_at, MIN(created_at) as created_at
                FROM conversations
                GROUP BY session_id, agent_name
                ORDER BY last_at DESC
                LIMIT ?
            """, (limit,)).fetchall()
        conn.close()

        sessions = []
        for r in rows:
            first_msg = (r[3] or "")[:60]
            sessions.append(SessionInfo(
                session_id=r[0],
                agent_name=r[1],
                message_count=r[2],
                first_message=first_msg,
                last_message_at=r[4] or "",
                created_at=r[5] or "",
            ))
        return sessions

    def get_latest_session(self, agent_name: str) -> str | None:
        """获取指定 Agent 的最新会话 ID"""
        conn = sqlite3.connect(self._db_path)
        row = conn.execute(
            "SELECT session_id FROM conversations WHERE agent_name = ? ORDER BY id DESC LIMIT 1",
            (agent_name,),
        ).fetchone()
        conn.close()
        return row[0] if row else None

    def delete_session(self, session_id: str) -> int:
        """删除会话，返回删除的消息数"""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.execute(
            "DELETE FROM conversations WHERE session_id = ?",
            (session_id,),
        )
        count = cursor.rowcount
        conn.commit()
        conn.close()
        logger.info(f"已删除会话 {session_id} ({count} 条消息)")
        return count

    def load_messages(self, session_id: str, agent_name: str, limit: int = 50) -> list[dict]:
        """加载会话历史消息"""
        conn = sqlite3.connect(self._db_path)
        rows = conn.execute(
            "SELECT role, content, created_at FROM conversations "
            "WHERE session_id = ? AND agent_name = ? ORDER BY id DESC LIMIT ?",
            (session_id, agent_name, limit),
        ).fetchall()
        conn.close()
        return [{"role": r[0], "content": r[1], "created_at": r[2]} for r in reversed(rows)]

    def session_count(self, agent_name: str | None = None) -> int:
        """统计会话数量"""
        conn = sqlite3.connect(self._db_path)
        if agent_name:
            count = conn.execute(
                "SELECT COUNT(DISTINCT session_id) FROM conversations WHERE agent_name = ?",
                (agent_name,),
            ).fetchone()[0]
        else:
            count = conn.execute(
                "SELECT COUNT(DISTINCT session_id) FROM conversations",
            ).fetchone()[0]
        conn.close()
        return count
