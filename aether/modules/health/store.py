"""健康管理 — SQLite 存储"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from loguru import logger

from aether.config import AETHER_HOME

DB_PATH = AETHER_HOME / "data" / "db" / "health.db"

# 健康指标类型
METRIC_TYPES = {
    "sleep": {"unit": "小时", "label": "睡眠", "icon": "🌙", "good_range": (7, 9)},
    "exercise": {"unit": "分钟", "label": "运动", "icon": "🏃", "good_range": (30, 120)},
    "mood": {"unit": "分", "label": "心情", "icon": "😊", "good_range": (3, 5)},
    "weight": {"unit": "kg", "label": "体重", "icon": "⚖️", "good_range": None},
    "water": {"unit": "ml", "label": "饮水", "icon": "💧", "good_range": (2000, 3000)},
    "heart_rate": {"unit": "bpm", "label": "心率", "icon": "❤️", "good_range": (50, 100)},
}


@dataclass
class HealthRecord:
    id: int
    metric: str
    value: float
    note: str = ""
    record_date: str = ""  # YYYY-MM-DD
    created_at: str = ""


class HealthStore:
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
            CREATE TABLE IF NOT EXISTS health_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric TEXT NOT NULL,
                value REAL NOT NULL,
                note TEXT DEFAULT '',
                record_date TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_health_date ON health_records(record_date);
            CREATE INDEX IF NOT EXISTS idx_health_metric ON health_records(metric);
        """)
        conn.commit()
        conn.close()

    def log(self, metric: str, value: float, note: str = "", date: str | None = None) -> int:
        """记录健康数据"""
        if metric not in METRIC_TYPES:
            raise ValueError(f"不支持的指标: {metric}，可选: {', '.join(METRIC_TYPES.keys())}")
        record_date = date or datetime.now().strftime("%Y-%m-%d")
        now = datetime.now().isoformat()
        conn = self._conn()
        cur = conn.execute(
            "INSERT INTO health_records (metric, value, note, record_date, created_at) VALUES (?, ?, ?, ?, ?)",
            (metric, value, note, record_date, now),
        )
        record_id = cur.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"记录 {metric}: {value} {METRIC_TYPES[metric]['unit']} ({record_date})")
        return record_id

    def get_today(self, metric: str | None = None) -> list[HealthRecord]:
        """获取今日记录"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self.get_by_date(today, metric=metric)

    def get_by_date(self, date: str, metric: str | None = None) -> list[HealthRecord]:
        """获取某天的记录"""
        conn = self._conn()
        if metric:
            rows = conn.execute(
                "SELECT * FROM health_records WHERE record_date = ? AND metric = ? ORDER BY created_at",
                (date, metric),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM health_records WHERE record_date = ? ORDER BY metric, created_at",
                (date,),
            ).fetchall()
        conn.close()
        return [HealthRecord(**dict(r)) for r in rows]

    def get_range(self, days: int = 7, metric: str | None = None) -> list[HealthRecord]:
        """获取最近 N 天的记录"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        conn = self._conn()
        if metric:
            rows = conn.execute(
                "SELECT * FROM health_records WHERE record_date >= ? AND metric = ? ORDER BY record_date, created_at",
                (start, metric),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM health_records WHERE record_date >= ? ORDER BY record_date, metric",
                (start,),
            ).fetchall()
        conn.close()
        return [HealthRecord(**dict(r)) for r in rows]

    def get_summary(self, days: int = 7) -> dict:
        """获取健康数据摘要（各指标的平均值、最新值等）"""
        records = self.get_range(days)
        by_metric: dict[str, list[float]] = {}
        for r in records:
            by_metric.setdefault(r.metric, []).append(r.value)

        summary = {}
        for metric, values in by_metric.items():
            info = METRIC_TYPES.get(metric, {})
            avg = sum(values) / len(values)
            latest = values[-1]
            summary[metric] = {
                "label": info.get("label", metric),
                "icon": info.get("icon", "📊"),
                "unit": info.get("unit", ""),
                "avg": round(avg, 1),
                "latest": latest,
                "min": min(values),
                "max": max(values),
                "count": len(values),
                "good_range": info.get("good_range"),
            }
        return summary

    def get_trend(self, metric: str, days: int = 14) -> list[dict]:
        """获取某指标的趋势数据（按天聚合）"""
        records = self.get_range(days, metric=metric)
        by_date: dict[str, list[float]] = {}
        for r in records:
            by_date.setdefault(r.record_date, []).append(r.value)

        trend = []
        for date in sorted(by_date.keys()):
            values = by_date[date]
            trend.append({
                "date": date,
                "avg": round(sum(values) / len(values), 1),
                "min": min(values),
                "max": max(values),
                "count": len(values),
            })
        return trend

    def delete_record(self, record_id: int) -> bool:
        """删除记录"""
        conn = self._conn()
        cur = conn.execute("DELETE FROM health_records WHERE id = ?", (record_id,))
        conn.commit()
        conn.close()
        return cur.rowcount > 0
