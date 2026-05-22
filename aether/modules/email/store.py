"""邮件存储（SQLite）"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from loguru import logger

from aether.config import AETHER_HOME
from aether.modules.email.imap_client import EmailMessage

DB_PATH = AETHER_HOME / "data" / "db" / "email.db"


class EmailStore:
    """邮件元数据存储"""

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
            conn.execute("""
                CREATE TABLE IF NOT EXISTS emails (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    uid INTEGER NOT NULL UNIQUE,
                    sender TEXT NOT NULL DEFAULT '',
                    to_addr TEXT NOT NULL DEFAULT '',
                    subject TEXT NOT NULL DEFAULT '',
                    body_preview TEXT NOT NULL DEFAULT '',
                    received_at TEXT NOT NULL DEFAULT '',
                    has_attachment INTEGER NOT NULL DEFAULT 0,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_email_uid ON emails(uid)")

    def save_mail(self, mail: EmailMessage) -> int:
        """保存邮件（UID 重复则跳过）"""
        with self._get_conn() as conn:
            try:
                cur = conn.execute(
                    """INSERT INTO emails (uid, sender, to_addr, subject, body_preview, received_at, has_attachment)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (mail.uid, mail.sender, mail.to, mail.subject, mail.body_preview,
                     mail.received_at, int(mail.has_attachment)),
                )
                return cur.lastrowid or 0
            except sqlite3.IntegrityError:
                # UID 已存在，跳过
                return 0

    def save_batch(self, mails: list[EmailMessage]) -> int:
        """批量保存，返回新增数量"""
        count = 0
        for m in mails:
            if self.save_mail(m) > 0:
                count += 1
        return count

    def get_recent(self, limit: int = 20) -> list[dict]:
        """获取最近邮件"""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM emails ORDER BY uid DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_unread(self) -> list[dict]:
        """获取未读邮件"""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM emails WHERE is_read = 0 ORDER BY uid DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_last_uid(self) -> int:
        """获取最大的 UID"""
        with self._get_conn() as conn:
            row = conn.execute("SELECT MAX(uid) as max_uid FROM emails").fetchone()
        return row["max_uid"] or 0

    def get_unread_count(self) -> int:
        """未读邮件数"""
        with self._get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) as cnt FROM emails WHERE is_read = 0").fetchone()
        return row["cnt"]

    def mark_read(self, email_id: int) -> bool:
        """标记已读"""
        with self._get_conn() as conn:
            cur = conn.execute("UPDATE emails SET is_read = 1 WHERE id = ?", (email_id,))
            return cur.rowcount > 0

    def mark_all_read(self) -> int:
        """全部标记已读"""
        with self._get_conn() as conn:
            cur = conn.execute("UPDATE emails SET is_read = 1 WHERE is_read = 0")
            return cur.rowcount

    def get_count(self) -> int:
        """总邮件数"""
        with self._get_conn() as conn:
            row = conn.execute("SELECT COUNT(*) as cnt FROM emails").fetchone()
        return row["cnt"]
