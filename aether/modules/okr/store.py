"""OKR 目标管理 — SQLite 存储"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from loguru import logger

from aether.config import AETHER_HOME

DB_PATH = AETHER_HOME / "data" / "db" / "okr.db"


@dataclass
class Objective:
    id: int
    title: str
    status: str  # active / completed / paused
    deadline: Optional[str] = None
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""


@dataclass
class KeyResult:
    id: int
    objective_id: int
    title: str
    progress: int = 0  # 0-100
    status: str = "active"  # active / completed
    deadline: Optional[str] = None
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""


class OKRStore:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self):
        conn = self._conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS objectives (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                deadline TEXT,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS key_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                objective_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                progress INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active',
                deadline TEXT,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (objective_id) REFERENCES objectives(id) ON DELETE CASCADE
            );
        """)
        conn.commit()
        conn.close()

    # === Objectives ===

    def add_objective(self, title: str, deadline: str | None = None, notes: str = "") -> int:
        now = datetime.now().isoformat()
        conn = self._conn()
        cur = conn.execute(
            "INSERT INTO objectives (title, status, deadline, notes, created_at, updated_at) VALUES (?, 'active', ?, ?, ?, ?)",
            (title, deadline, notes, now, now),
        )
        obj_id = cur.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"创建目标 #{obj_id}: {title}")
        return obj_id

    def get_objective(self, obj_id: int) -> Objective | None:
        conn = self._conn()
        row = conn.execute("SELECT * FROM objectives WHERE id = ?", (obj_id,)).fetchone()
        conn.close()
        if not row:
            return None
        return Objective(**dict(row))

    def list_objectives(self, status: str | None = None) -> list[Objective]:
        conn = self._conn()
        if status:
            rows = conn.execute("SELECT * FROM objectives WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM objectives ORDER BY created_at DESC").fetchall()
        conn.close()
        return [Objective(**dict(r)) for r in rows]

    def update_objective(self, obj_id: int, **kwargs) -> bool:
        allowed = {"title", "status", "deadline", "notes"}
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return False
        updates["updated_at"] = datetime.now().isoformat()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [obj_id]
        conn = self._conn()
        cur = conn.execute(f"UPDATE objectives SET {set_clause} WHERE id = ?", values)
        conn.commit()
        conn.close()
        return cur.rowcount > 0

    def delete_objective(self, obj_id: int) -> bool:
        conn = self._conn()
        # 先删关联的 KR
        conn.execute("DELETE FROM key_results WHERE objective_id = ?", (obj_id,))
        cur = conn.execute("DELETE FROM objectives WHERE id = ?", (obj_id,))
        conn.commit()
        conn.close()
        return cur.rowcount > 0

    # === Key Results ===

    def add_key_result(self, objective_id: int, title: str, deadline: str | None = None, notes: str = "") -> int:
        now = datetime.now().isoformat()
        conn = self._conn()
        cur = conn.execute(
            "INSERT INTO key_results (objective_id, title, progress, status, deadline, notes, created_at, updated_at) VALUES (?, ?, 0, 'active', ?, ?, ?, ?)",
            (objective_id, title, deadline, notes, now, now),
        )
        kr_id = cur.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"创建 KR #{kr_id}: {title}")
        return kr_id

    def get_key_result(self, kr_id: int) -> KeyResult | None:
        conn = self._conn()
        row = conn.execute("SELECT * FROM key_results WHERE id = ?", (kr_id,)).fetchone()
        conn.close()
        if not row:
            return None
        return KeyResult(**dict(row))

    def list_key_results(self, objective_id: int) -> list[KeyResult]:
        conn = self._conn()
        rows = conn.execute("SELECT * FROM key_results WHERE objective_id = ? ORDER BY created_at", (objective_id,)).fetchall()
        conn.close()
        return [KeyResult(**dict(r)) for r in rows]

    def update_key_result(self, kr_id: int, **kwargs) -> bool:
        allowed = {"title", "progress", "status", "deadline", "notes"}
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return False
        updates["updated_at"] = datetime.now().isoformat()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [kr_id]
        conn = self._conn()
        cur = conn.execute(f"UPDATE key_results SET {set_clause} WHERE id = ?", values)
        conn.commit()
        conn.close()
        return cur.rowcount > 0

    def delete_key_result(self, kr_id: int) -> bool:
        conn = self._conn()
        cur = conn.execute("DELETE FROM key_results WHERE id = ?", (kr_id,))
        conn.commit()
        conn.close()
        return cur.rowcount > 0

    # === 聚合 ===

    def get_progress(self, obj_id: int) -> dict:
        """获取目标整体进度"""
        krs = self.list_key_results(obj_id)
        if not krs:
            return {"total": 0, "completed": 0, "avg_progress": 0}
        completed = sum(1 for kr in krs if kr.status == "completed")
        avg_progress = sum(kr.progress for kr in krs) / len(krs)
        return {
            "total": len(krs),
            "completed": completed,
            "avg_progress": round(avg_progress, 1),
        }

    def get_all_progress(self) -> list[dict]:
        """获取所有活跃目标的进度概览"""
        objectives = self.list_objectives(status="active")
        result = []
        for obj in objectives:
            progress = self.get_progress(obj.id)
            result.append({"objective": obj, **progress})
        return result
