"""RSS 订阅源管理 + 文章抓取"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import feedparser
import httpx
from loguru import logger

from aether.config import AETHER_HOME

DB_PATH = AETHER_HOME / "data" / "db" / "info.db"


@dataclass
class Feed:
    id: int
    title: str
    url: str
    category: str
    last_fetched: str | None
    created_at: str


@dataclass
class Article:
    id: int
    feed_id: int
    title: str
    url: str
    summary: str
    content: str
    published_at: str
    fetched_at: str


class FeedStore:
    """RSS 源 + 文章存储"""

    def __init__(self, db_path: Path | None = None):
        self._db_path = db_path or DB_PATH
        self._ensure_db()

    def _ensure_db(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS feeds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL DEFAULT 'general',
                last_fetched TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                feed_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                summary TEXT,
                content TEXT,
                published_at TEXT,
                is_read INTEGER NOT NULL DEFAULT 0,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (feed_id) REFERENCES feeds(id) ON DELETE CASCADE
            )
        """)
        # 兼容旧表：添加 is_read 列
        try:
            conn.execute("ALTER TABLE articles ADD COLUMN is_read INTEGER NOT NULL DEFAULT 0")
        except sqlite3.OperationalError:
            pass  # 列已存在
        conn.commit()
        conn.close()

    # === 源管理 ===

    def add_feed(self, url: str, title: str = "", category: str = "general") -> int:
        """添加 RSS 源，返回 feed_id"""
        if not title:
            title = url
        conn = sqlite3.connect(self._db_path)
        try:
            cursor = conn.execute(
                "INSERT INTO feeds (title, url, category) VALUES (?, ?, ?)",
                (title, url, category),
            )
            feed_id = cursor.lastrowid
            conn.commit()
            logger.info(f"已添加 RSS 源: {title} (id={feed_id})")
            return feed_id
        except sqlite3.IntegrityError:
            raise ValueError(f"RSS 源已存在: {url}")
        finally:
            conn.close()

    def list_feeds(self, category: str | None = None) -> list[Feed]:
        """列出所有 RSS 源"""
        conn = sqlite3.connect(self._db_path)
        if category:
            rows = conn.execute(
                "SELECT id, title, url, category, last_fetched, created_at FROM feeds WHERE category = ? ORDER BY created_at DESC",
                (category,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, title, url, category, last_fetched, created_at FROM feeds ORDER BY created_at DESC",
            ).fetchall()
        conn.close()
        return [Feed(id=r[0], title=r[1], url=r[2], category=r[3], last_fetched=r[4], created_at=r[5]) for r in rows]

    def remove_feed(self, feed_id: int) -> bool:
        """删除 RSS 源及其文章"""
        conn = sqlite3.connect(self._db_path)
        conn.execute("DELETE FROM articles WHERE feed_id = ?", (feed_id,))
        cursor = conn.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
        conn.commit()
        conn.close()
        if cursor.rowcount > 0:
            logger.info(f"已删除 RSS 源 id={feed_id}")
            return True
        return False

    # === 文章管理 ===

    def add_article(self, feed_id: int, title: str, url: str, summary: str = "", content: str = "", published_at: str = "") -> bool:
        """添加文章，URL 去重。返回是否新增"""
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute(
                "INSERT INTO articles (feed_id, title, url, summary, content, published_at) VALUES (?, ?, ?, ?, ?, ?)",
                (feed_id, title, url, summary, content, published_at),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False  # 已存在
        finally:
            conn.close()

    def get_unread_articles(self, limit: int = 50) -> list[Article]:
        """获取未读文章"""
        conn = sqlite3.connect(self._db_path)
        rows = conn.execute(
            "SELECT id, feed_id, title, url, summary, content, published_at, fetched_at "
            "FROM articles WHERE is_read = 0 ORDER BY fetched_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
        return [Article(id=r[0], feed_id=r[1], title=r[2], url=r[3], summary=r[4], content=r[5], published_at=r[6], fetched_at=r[7]) for r in rows]

    def get_today_articles(self) -> list[Article]:
        """获取今日文章"""
        today = datetime.now().strftime("%Y-%m-%d")
        conn = sqlite3.connect(self._db_path)
        rows = conn.execute(
            "SELECT id, feed_id, title, url, summary, content, published_at, fetched_at "
            "FROM articles WHERE fetched_at >= ? ORDER BY fetched_at DESC",
            (today,),
        ).fetchall()
        conn.close()
        return [Article(id=r[0], feed_id=r[1], title=r[2], url=r[3], summary=r[4], content=r[5], published_at=r[6], fetched_at=r[7]) for r in rows]

    def mark_read(self, article_id: int) -> None:
        """标记文章为已读"""
        conn = sqlite3.connect(self._db_path)
        conn.execute("UPDATE articles SET is_read = 1 WHERE id = ?", (article_id,))
        conn.commit()
        conn.close()

    def mark_all_read(self, feed_id: int | None = None) -> None:
        """标记所有文章为已读"""
        conn = sqlite3.connect(self._db_path)
        if feed_id:
            conn.execute("UPDATE articles SET is_read = 1 WHERE feed_id = ?", (feed_id,))
        else:
            conn.execute("UPDATE articles SET is_read = 1")
        conn.commit()
        conn.close()

    def article_count(self) -> int:
        conn = sqlite3.connect(self._db_path)
        count = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        conn.close()
        return count

    def feed_count(self) -> int:
        conn = sqlite3.connect(self._db_path)
        count = conn.execute("SELECT COUNT(*) FROM feeds").fetchone()[0]
        conn.close()
        return count


async def fetch_feed(url: str) -> dict:
    """解析 RSS 源，返回 feed 元信息 + entries"""
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()

    feed = feedparser.parse(resp.text)
    if feed.bozo and not feed.entries:
        raise ValueError(f"无法解析 RSS 源: {url}")

    info = {
        "title": feed.feed.get("title", url),
        "link": feed.feed.get("link", ""),
        "entries": [],
    }

    for entry in feed.entries:
        info["entries"].append({
            "title": entry.get("title", ""),
            "url": entry.get("link", ""),
            "summary": entry.get("summary", "")[:500],
            "published": entry.get("published", ""),
        })

    return info


async def fetch_article_content(url: str) -> str:
    """用 Jina Reader 抓取文章全文"""
    jina_url = f"https://r.jina.ai/{url}"
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(jina_url, headers={"Accept": "text/plain"})
            resp.raise_for_status()
            content = resp.text
    except Exception as e:
        logger.warning(f"文章全文抓取失败: {e}")
        return ""

    # 截断过长内容
    if len(content) > 10000:
        content = content[:10000] + "\n\n... (内容已截断)"
    return content


async def fetch_and_store(store: FeedStore, fetch_full_text: bool = False) -> dict:
    """抓取所有源的最新文章，存入数据库。返回统计"""
    feeds = store.list_feeds()
    if not feeds:
        return {"feeds": 0, "new_articles": 0, "errors": 0}

    total_new = 0
    total_errors = 0

    for feed in feeds:
        try:
            info = await fetch_feed(feed.url)
            new_count = 0

            for entry in info["entries"]:
                # 抓取全文（可选）
                content = ""
                if fetch_full_text and entry["url"]:
                    content = await fetch_article_content(entry["url"])

                added = store.add_article(
                    feed_id=feed.id,
                    title=entry["title"],
                    url=entry["url"],
                    summary=entry["summary"],
                    content=content,
                    published_at=entry["published"],
                )
                if added:
                    new_count += 1

            # 更新 last_fetched
            conn = sqlite3.connect(store._db_path)
            conn.execute(
                "UPDATE feeds SET last_fetched = CURRENT_TIMESTAMP WHERE id = ?",
                (feed.id,),
            )
            conn.commit()
            conn.close()

            total_new += new_count
            logger.info(f"[{feed.title}] 新增 {new_count} 篇文章")

        except Exception as e:
            total_errors += 1
            logger.error(f"[{feed.title}] 抓取失败: {e}")

    return {"feeds": len(feeds), "new_articles": total_new, "errors": total_errors}
