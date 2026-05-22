"""LLM Provider 配置存储"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from loguru import logger

from aether.config import AETHER_HOME, settings

DB_PATH = AETHER_HOME / "data" / "db" / "aether.db"


@dataclass
class LLMProviderConfig:
    id: int
    name: str
    api_key: str
    api_base: str
    model: str
    is_active: bool
    created_at: str = ""


class LLMProviderStore:
    def __init__(self) -> None:
        self.db_path = DB_PATH
        self._ensure_table()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_table(self) -> None:
        conn = self._conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS llm_providers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                api_key TEXT NOT NULL,
                api_base TEXT NOT NULL,
                model TEXT NOT NULL,
                is_active INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()
        # 自动迁移：如果表为空，把当前 config 中的 MiMo 配置导入
        row = conn.execute("SELECT COUNT(*) FROM llm_providers").fetchone()
        if row[0] == 0:
            conn.execute(
                "INSERT INTO llm_providers (name, api_key, api_base, model, is_active) VALUES (?, ?, ?, ?, 1)",
                ("MiMo", settings.mimo_api_key, settings.mimo_api_base, settings.mimo_model),
            )
            conn.commit()
            logger.info("已将 MiMo 配置迁移到 llm_providers 表")
        conn.close()

    def list_all(self) -> list[LLMProviderConfig]:
        conn = self._conn()
        rows = conn.execute("SELECT * FROM llm_providers ORDER BY is_active DESC, id").fetchall()
        conn.close()
        return [self._row_to_config(r) for r in rows]

    def get(self, provider_id: int) -> Optional[LLMProviderConfig]:
        conn = self._conn()
        row = conn.execute("SELECT * FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
        conn.close()
        return self._row_to_config(row) if row else None

    def get_active(self) -> Optional[LLMProviderConfig]:
        conn = self._conn()
        row = conn.execute("SELECT * FROM llm_providers WHERE is_active = 1 LIMIT 1").fetchone()
        conn.close()
        return self._row_to_config(row) if row else None

    def add(self, name: str, api_key: str, api_base: str, model: str, set_active: bool = False) -> int:
        conn = self._conn()
        if set_active:
            conn.execute("UPDATE llm_providers SET is_active = 0")
        cursor = conn.execute(
            "INSERT INTO llm_providers (name, api_key, api_base, model, is_active) VALUES (?, ?, ?, ?, ?)",
            (name, api_key, api_base.rstrip("/"), model, 1 if set_active else 0),
        )
        provider_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return provider_id

    def update(self, provider_id: int, name: str, api_key: str, api_base: str, model: str) -> bool:
        conn = self._conn()
        cursor = conn.execute(
            "UPDATE llm_providers SET name = ?, api_key = ?, api_base = ?, model = ? WHERE id = ?",
            (name, api_key, api_base.rstrip("/"), model, provider_id),
        )
        conn.commit()
        ok = cursor.rowcount > 0
        conn.close()
        return ok

    def set_active(self, provider_id: int) -> bool:
        conn = self._conn()
        conn.execute("UPDATE llm_providers SET is_active = 0")
        cursor = conn.execute("UPDATE llm_providers SET is_active = 1 WHERE id = ?", (provider_id,))
        conn.commit()
        ok = cursor.rowcount > 0
        conn.close()
        return ok

    def delete(self, provider_id: int) -> bool:
        conn = self._conn()
        # 不能删除当前活跃的 provider
        row = conn.execute("SELECT is_active FROM llm_providers WHERE id = ?", (provider_id,)).fetchone()
        if row and row["is_active"]:
            conn.close()
            return False
        cursor = conn.execute("DELETE FROM llm_providers WHERE id = ?", (provider_id,))
        conn.commit()
        ok = cursor.rowcount > 0
        conn.close()
        return ok

    @staticmethod
    def _row_to_config(row: sqlite3.Row) -> LLMProviderConfig:
        return LLMProviderConfig(
            id=row["id"],
            name=row["name"],
            api_key=row["api_key"],
            api_base=row["api_base"],
            model=row["model"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"] or "",
        )
