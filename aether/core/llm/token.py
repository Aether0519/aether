"""Token 消耗追踪"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, date
from pathlib import Path

from loguru import logger

from aether.config import AETHER_HOME


@dataclass
class TokenTracker:
    """Token 消耗统计（内存 + SQLite 持久化）"""

    _total_prompt: int = 0
    _total_completion: int = 0
    _total_tokens: int = 0
    _request_count: int = 0
    _by_agent: dict[str, dict[str, int]] = field(default_factory=dict)
    _db_path: Path = field(default_factory=lambda: AETHER_HOME / "data" / "db" / "token_usage.db")

    def _ensure_db(self) -> sqlite3.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS token_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                agent_name TEXT NOT NULL DEFAULT 'unknown',
                prompt_tokens INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                model TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        return conn

    def record(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        agent_name: str = "unknown",
        model: str = "",
    ) -> None:
        """记录一次请求的 Token 消耗"""
        total = prompt_tokens + completion_tokens

        # 内存统计
        self._total_prompt += prompt_tokens
        self._total_completion += completion_tokens
        self._total_tokens += total
        self._request_count += 1

        # 按 Agent 统计
        if agent_name not in self._by_agent:
            self._by_agent[agent_name] = {"prompt": 0, "completion": 0, "total": 0, "count": 0}
        agent = self._by_agent[agent_name]
        agent["prompt"] += prompt_tokens
        agent["completion"] += completion_tokens
        agent["total"] += total
        agent["count"] += 1

        # 持久化到 SQLite
        try:
            conn = self._ensure_db()
            conn.execute(
                "INSERT INTO token_usage (date, agent_name, prompt_tokens, completion_tokens, total_tokens, model) VALUES (?, ?, ?, ?, ?, ?)",
                (date.today().isoformat(), agent_name, prompt_tokens, completion_tokens, total, model),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning(f"Token 消耗持久化失败: {e}")

    @property
    def summary(self) -> str:
        return (
            f"请求次数: {self._request_count} | "
            f"输入 Token: {self._total_prompt:,} | "
            f"输出 Token: {self._total_completion:,} | "
            f"总计: {self._total_tokens:,}"
        )

    def summary_by_agent(self) -> str:
        """按 Agent 维度的消耗统计"""
        if not self._by_agent:
            return "暂无消耗记录"
        lines = ["Agent Token 消耗:"]
        for name, stats in sorted(self._by_agent.items(), key=lambda x: x[1]["total"], reverse=True):
            lines.append(f"  {name}: {stats['total']:,} tokens ({stats['count']} 次)")
        return "\n".join(lines)

    def get_daily_stats(self, target_date: str | None = None) -> dict:
        """获取某天的消耗统计（从 SQLite 查询）"""
        target = target_date or date.today().isoformat()
        try:
            conn = self._ensure_db()
            row = conn.execute(
                "SELECT SUM(prompt_tokens), SUM(completion_tokens), SUM(total_tokens), COUNT(*) FROM token_usage WHERE date = ?",
                (target,),
            ).fetchone()
            conn.close()
            return {
                "date": target,
                "prompt_tokens": row[0] or 0,
                "completion_tokens": row[1] or 0,
                "total_tokens": row[2] or 0,
                "request_count": row[3] or 0,
            }
        except Exception:
            return {"date": target, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "request_count": 0}

    def get_monthly_stats(self, year_month: str | None = None) -> dict:
        """获取某月的消耗统计"""
        ym = year_month or date.today().strftime("%Y-%m")
        try:
            conn = self._ensure_db()
            row = conn.execute(
                "SELECT SUM(prompt_tokens), SUM(completion_tokens), SUM(total_tokens), COUNT(*) FROM token_usage WHERE date LIKE ?",
                (f"{ym}%",),
            ).fetchone()
            conn.close()
            return {
                "month": ym,
                "prompt_tokens": row[0] or 0,
                "completion_tokens": row[1] or 0,
                "total_tokens": row[2] or 0,
                "request_count": row[3] or 0,
            }
        except Exception:
            return {"month": ym, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "request_count": 0}

    @property
    def total_tokens(self) -> int:
        return self._total_tokens

    @property
    def request_count(self) -> int:
        return self._request_count


# 全局追踪器
token_tracker = TokenTracker()
