"""运行指标采集与存储"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from loguru import logger

from aether.config import AETHER_HOME

DB_PATH = AETHER_HOME / "data" / "db" / "review.db"


@dataclass
class MetricEvent:
    id: int
    event_type: str  # command / feature / error / search
    event_name: str  # 具体名称，如 "kb add" / "web_search"
    detail: str = ""
    created_at: str = ""


class MetricsStore:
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
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                event_name TEXT NOT NULL,
                detail TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_metrics_type ON metrics(event_type);
            CREATE INDEX IF NOT EXISTS idx_metrics_time ON metrics(created_at);
        """)
        conn.commit()
        conn.close()

    def record(self, event_type: str, event_name: str, detail: str = "") -> None:
        """记录一次事件"""
        try:
            conn = self._conn()
            conn.execute(
                "INSERT INTO metrics (event_type, event_name, detail, created_at) VALUES (?, ?, ?, ?)",
                (event_type, event_name, detail, datetime.now().isoformat()),
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning(f"指标记录失败: {e}")

    def get_events(self, days: int = 7, event_type: str | None = None) -> list[MetricEvent]:
        """获取事件列表"""
        start = (datetime.now() - timedelta(days=days)).isoformat()
        conn = self._conn()
        if event_type:
            rows = conn.execute(
                "SELECT * FROM metrics WHERE created_at >= ? AND event_type = ? ORDER BY created_at DESC",
                (start, event_type),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM metrics WHERE created_at >= ? ORDER BY created_at DESC",
                (start,),
            ).fetchall()
        conn.close()
        return [MetricEvent(**dict(r)) for r in rows]

    def get_command_stats(self, days: int = 7) -> list[dict]:
        """获取命令使用统计"""
        start = (datetime.now() - timedelta(days=days)).isoformat()
        conn = self._conn()
        rows = conn.execute(
            """SELECT event_name, COUNT(*) as count
               FROM metrics WHERE created_at >= ? AND event_type = 'command'
               GROUP BY event_name ORDER BY count DESC""",
            (start,),
        ).fetchall()
        conn.close()
        return [{"name": r["event_name"], "count": r["count"]} for r in rows]

    def get_feature_stats(self, days: int = 7) -> list[dict]:
        """获取功能使用统计"""
        start = (datetime.now() - timedelta(days=days)).isoformat()
        conn = self._conn()
        rows = conn.execute(
            """SELECT event_name, COUNT(*) as count
               FROM metrics WHERE created_at >= ? AND event_type = 'feature'
               GROUP BY event_name ORDER BY count DESC""",
            (start,),
        ).fetchall()
        conn.close()
        return [{"name": r["event_name"], "count": r["count"]} for r in rows]

    def get_error_stats(self, days: int = 7) -> list[dict]:
        """获取错误统计"""
        start = (datetime.now() - timedelta(days=days)).isoformat()
        conn = self._conn()
        rows = conn.execute(
            """SELECT event_name, detail, COUNT(*) as count
               FROM metrics WHERE created_at >= ? AND event_type = 'error'
               GROUP BY event_name ORDER BY count DESC LIMIT 10""",
            (start,),
        ).fetchall()
        conn.close()
        return [{"name": r["event_name"], "detail": r["detail"], "count": r["count"]} for r in rows]

    def get_search_stats(self, days: int = 7) -> dict:
        """获取搜索使用统计"""
        start = (datetime.now() - timedelta(days=days)).isoformat()
        conn = self._conn()
        row = conn.execute(
            "SELECT COUNT(*) as total FROM metrics WHERE created_at >= ? AND event_type = 'search'",
            (start,),
        ).fetchone()
        queries = conn.execute(
            """SELECT event_name, COUNT(*) as count FROM metrics
               WHERE created_at >= ? AND event_type = 'search'
               GROUP BY event_name ORDER BY count DESC LIMIT 5""",
            (start,),
        ).fetchall()
        conn.close()
        return {
            "total": row["total"] or 0,
            "top_queries": [{"name": q["event_name"], "count": q["count"]} for q in queries],
        }

    def get_daily_activity(self, days: int = 7) -> list[dict]:
        """获取每日活动量"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        conn = self._conn()
        rows = conn.execute(
            """SELECT DATE(created_at) as date, event_type, COUNT(*) as count
               FROM metrics WHERE DATE(created_at) >= ?
               GROUP BY DATE(created_at), event_type ORDER BY date""",
            (start,),
        ).fetchall()
        conn.close()
        # 按日期聚合
        type_map = {"command": "commands", "feature": "features", "error": "errors", "search": "searches"}
        by_date: dict[str, dict] = {}
        for r in rows:
            d = r["date"]
            if d not in by_date:
                by_date[d] = {"date": d, "total": 0, "commands": 0, "features": 0, "errors": 0, "searches": 0}
            by_date[d]["total"] += r["count"]
            type_key = type_map.get(r["event_type"])
            if type_key:
                by_date[d][type_key] += r["count"]
        return sorted(by_date.values(), key=lambda x: x["date"])

    def get_token_summary(self, days: int = 7) -> dict:
        """获取 Token 消耗汇总（从 token_usage.db）"""
        try:
            token_db = AETHER_HOME / "data" / "db" / "token_usage.db"
            if not token_db.exists():
                return {"total": 0, "requests": 0, "by_agent": []}
            conn = sqlite3.connect(token_db)
            conn.row_factory = sqlite3.Row
            start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            row = conn.execute(
                "SELECT SUM(total_tokens), COUNT(*) FROM token_usage WHERE date >= ?",
                (start,),
            ).fetchone()
            agents = conn.execute(
                """SELECT agent_name, SUM(total_tokens) as tokens, COUNT(*) as requests
                   FROM token_usage WHERE date >= ? GROUP BY agent_name ORDER BY tokens DESC""",
                (start,),
            ).fetchall()
            conn.close()
            return {
                "total": row[0] or 0,
                "requests": row[1] or 0,
                "by_agent": [{"name": a["agent_name"], "tokens": a["tokens"], "requests": a["requests"]} for a in agents],
            }
        except Exception:
            return {"total": 0, "requests": 0, "by_agent": []}


# 全局实例
metrics_store = MetricsStore()


def record_command(command: str, detail: str = "") -> None:
    """快捷记录命令调用"""
    metrics_store.record("command", command, detail)


def record_feature(feature: str, detail: str = "") -> None:
    """快捷记录功能使用"""
    metrics_store.record("feature", feature, detail)


def record_error(error_type: str, detail: str = "") -> None:
    """快捷记录错误"""
    metrics_store.record("error", error_type, detail)


def record_search(query: str) -> None:
    """快捷记录搜索"""
    metrics_store.record("search", query)
