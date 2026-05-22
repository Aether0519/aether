"""巡检记录与提醒存储"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from loguru import logger

from aether.config import AETHER_HOME

DB_PATH = AETHER_HOME / "data" / "db" / "patrol.db"


@dataclass
class Reminder:
    id: int = 0
    level: str = "info"  # info / warning / critical
    title: str = ""
    detail: str = ""
    source: str = ""  # okr / health / kb / info / token
    dismissed: bool = False
    created_at: str = ""


@dataclass
class PatrolReport:
    id: int = 0
    okr_status: dict = field(default_factory=dict)
    health_status: dict = field(default_factory=dict)
    kb_status: dict = field(default_factory=dict)
    info_status: dict = field(default_factory=dict)
    token_stats: dict = field(default_factory=dict)
    session_stats: dict = field(default_factory=dict)
    reminders: list[dict] = field(default_factory=list)
    summary: str = ""
    created_at: str = ""


class PatrolStore:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @contextmanager
    def _get_conn(self):
        conn = self._conn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_tables(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS patrol_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    okr_status TEXT DEFAULT '{}',
                    health_status TEXT DEFAULT '{}',
                    kb_status TEXT DEFAULT '{}',
                    info_status TEXT DEFAULT '{}',
                    token_stats TEXT DEFAULT '{}',
                    session_stats TEXT DEFAULT '{}',
                    reminders TEXT DEFAULT '[]',
                    summary TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    level TEXT DEFAULT 'info',
                    title TEXT NOT NULL,
                    detail TEXT DEFAULT '',
                    source TEXT DEFAULT '',
                    dismissed INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_reminder_dismissed ON reminders(dismissed);
            """)

    def save_report(self, report: PatrolReport) -> int:
        with self._get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO patrol_reports
                   (okr_status, health_status, kb_status, info_status, token_stats, session_stats, reminders, summary, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    json.dumps(report.okr_status, ensure_ascii=False),
                    json.dumps(report.health_status, ensure_ascii=False),
                    json.dumps(report.kb_status, ensure_ascii=False),
                    json.dumps(report.info_status, ensure_ascii=False),
                    json.dumps(report.token_stats, ensure_ascii=False),
                    json.dumps(report.session_stats, ensure_ascii=False),
                    json.dumps(report.reminders, ensure_ascii=False),
                    report.summary,
                    datetime.now().isoformat(),
                ),
            )
            report_id = cur.lastrowid or 0
        logger.info(f"巡检报告 #{report_id} 已保存")
        return report_id

    def get_latest_report(self) -> PatrolReport | None:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM patrol_reports ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return None
        return self._row_to_report(row)

    def get_reports(self, days: int = 7) -> list[PatrolReport]:
        start = (datetime.now() - timedelta(days=days)).isoformat()
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM patrol_reports WHERE created_at >= ? ORDER BY id DESC", (start,)
            ).fetchall()
        return [self._row_to_report(r) for r in rows]

    def _row_to_report(self, row) -> PatrolReport:
        return PatrolReport(
            id=row["id"],
            okr_status=json.loads(row["okr_status"]),
            health_status=json.loads(row["health_status"]),
            kb_status=json.loads(row["kb_status"]),
            info_status=json.loads(row["info_status"]),
            token_stats=json.loads(row["token_stats"]),
            session_stats=json.loads(row["session_stats"]),
            reminders=json.loads(row["reminders"]),
            summary=row["summary"],
            created_at=row["created_at"],
        )

    # === 提醒 ===

    def save_reminder(self, reminder: Reminder) -> int:
        with self._get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO reminders (level, title, detail, source, dismissed, created_at) VALUES (?, ?, ?, ?, 0, ?)",
                (reminder.level, reminder.title, reminder.detail, reminder.source, datetime.now().isoformat()),
            )
            return cur.lastrowid or 0

    def get_pending_reminders(self) -> list[Reminder]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE dismissed = 0 ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_reminder(r) for r in rows]

    def dismiss_reminder(self, reminder_id: int) -> bool:
        with self._get_conn() as conn:
            cur = conn.execute("UPDATE reminders SET dismissed = 1 WHERE id = ?", (reminder_id,))
            return cur.rowcount > 0

    def clear_all_reminders(self) -> int:
        with self._get_conn() as conn:
            cur = conn.execute("UPDATE reminders SET dismissed = 1 WHERE dismissed = 0")
            return cur.rowcount

    def _row_to_reminder(self, row) -> Reminder:
        return Reminder(
            id=row["id"],
            level=row["level"],
            title=row["title"],
            detail=row["detail"],
            source=row["source"],
            dismissed=bool(row["dismissed"]),
            created_at=row["created_at"],
        )
