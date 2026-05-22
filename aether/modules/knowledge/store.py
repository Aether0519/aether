"""BM25 + SQLite 知识库存储（支持 PARA 分类）"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from loguru import logger
from rank_bm25 import BM25Plus

from aether.config import AETHER_HOME
from aether.modules.knowledge.chunker import TextChunk

DB_PATH = AETHER_HOME / "data" / "db" / "knowledge.db"

PARA_CATEGORIES = ("project", "area", "resource", "archive")


@dataclass
class SearchResult:
    """搜索结果"""
    content: str
    source: str
    doc_title: str
    para_category: str
    score: float
    chunk_index: int


class KnowledgeStore:
    """知识库存储：SQLite + BM25"""

    def __init__(self) -> None:
        self._db_path = DB_PATH
        self._bm25: BM25Plus | None = None
        self._chunk_data: list[dict] = []  # BM25 对应的块数据
        self._ensure_db()

    def _ensure_db(self) -> sqlite3.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT NOT NULL,
                title TEXT NOT NULL,
                para_category TEXT NOT NULL DEFAULT 'resource',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE
            )
        """)
        conn.commit()
        return conn

    def add_document(
        self,
        path: str,
        title: str,
        chunks: list[TextChunk],
        para: str = "resource",
        skip_rebuild: bool = False,
    ) -> int:
        """添加文档及其文本块。skip_rebuild=True 时跳过索引重建（用于批量导入）"""
        if para not in PARA_CATEGORIES:
            raise ValueError(f"无效的 PARA 分类: {para}，可选: {PARA_CATEGORIES}")

        conn = self._ensure_db()
        cursor = conn.execute(
            "INSERT INTO documents (path, title, para_category) VALUES (?, ?, ?)",
            (path, title, para),
        )
        doc_id = cursor.lastrowid

        for chunk in chunks:
            conn.execute(
                "INSERT INTO chunks (doc_id, content, chunk_index) VALUES (?, ?, ?)",
                (doc_id, chunk.content, chunk.index),
            )

        conn.commit()
        conn.close()

        if not skip_rebuild:
            self._rebuild_index()

        logger.debug(f"文档已导入: {title} (id={doc_id}, {len(chunks)} 块, PARA={para})")
        return doc_id

    def rebuild_index(self) -> None:
        """手动重建 BM25 索引（批量导入后调用）"""
        self._rebuild_index()

    def search(self, query: str, top_k: int = 5, para_filter: str | None = None) -> list[SearchResult]:
        """BM25 搜索"""
        if not self._chunk_data:
            self._rebuild_index()

        if not self._chunk_data:
            return []

        # BM25 检索
        import jieba
        tokenized_query = list(jieba.cut(query))
        scores = self._bm25.get_scores(tokenized_query)

        # 按分数排序
        scored = list(enumerate(scores))
        scored.sort(key=lambda x: x[1], reverse=True)

        results: list[SearchResult] = []
        for idx, score in scored[:top_k * 2]:  # 多取一些，后面过滤
            if score <= 0:
                continue
            data = self._chunk_data[idx]

            # PARA 过滤
            if para_filter and data["para_category"] != para_filter:
                continue

            results.append(SearchResult(
                content=data["content"],
                source=data["path"],
                doc_title=data["title"],
                para_category=data["para_category"],
                score=float(score),
                chunk_index=data["chunk_index"],
            ))

            if len(results) >= top_k:
                break

        return results

    def list_documents(self, para_filter: str | None = None) -> list[dict]:
        """列出文档（含块数）"""
        conn = self._ensure_db()
        if para_filter:
            rows = conn.execute(
                """SELECT d.id, d.path, d.title, d.para_category, d.created_at,
                          COUNT(c.id) as chunk_count
                   FROM documents d
                   LEFT JOIN chunks c ON c.doc_id = d.id
                   WHERE d.para_category = ?
                   GROUP BY d.id
                   ORDER BY d.created_at DESC""",
                (para_filter,),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT d.id, d.path, d.title, d.para_category, d.created_at,
                          COUNT(c.id) as chunk_count
                   FROM documents d
                   LEFT JOIN chunks c ON c.doc_id = d.id
                   GROUP BY d.id
                   ORDER BY d.created_at DESC""",
            ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def move_to_para(self, doc_id: int, new_para: str) -> bool:
        """移动文档到另一个 PARA 分类"""
        if new_para not in PARA_CATEGORIES:
            raise ValueError(f"无效的 PARA 分类: {new_para}")

        conn = self._ensure_db()
        cursor = conn.execute(
            "UPDATE documents SET para_category = ? WHERE id = ?",
            (new_para, doc_id),
        )
        conn.commit()
        conn.close()

        if cursor.rowcount > 0:
            self._rebuild_index()
            logger.info(f"文档 {doc_id} 已移至 {new_para}")
            return True
        return False

    def get_document_chunks(self, doc_id: int) -> dict | None:
        """获取文档及其所有文本块"""
        conn = self._ensure_db()
        doc = conn.execute(
            "SELECT id, path, title, para_category, created_at FROM documents WHERE id = ?",
            (doc_id,),
        ).fetchone()
        if not doc:
            conn.close()
            return None

        chunks = conn.execute(
            "SELECT content, chunk_index FROM chunks WHERE doc_id = ? ORDER BY chunk_index",
            (doc_id,),
        ).fetchall()
        conn.close()

        return {
            "id": doc["id"],
            "title": doc["title"],
            "path": doc["path"],
            "para_category": doc["para_category"],
            "created_at": doc["created_at"],
            "chunks": [{"content": c["content"], "index": c["chunk_index"]} for c in chunks],
            "full_content": "\n\n".join(c["content"] for c in chunks),
        }

    def delete_document(self, doc_id: int) -> bool:
        """删除文档及其所有块"""
        conn = self._ensure_db()
        conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        cursor = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.commit()
        conn.close()

        if cursor.rowcount > 0:
            self._rebuild_index()
            logger.info(f"文档 {doc_id} 已删除")
            return True
        return False

    def _rebuild_index(self) -> None:
        """从 SQLite 重建 BM25 索引"""
        conn = self._ensure_db()
        rows = conn.execute("""
            SELECT c.content, c.chunk_index, d.path, d.title, d.para_category
            FROM chunks c
            JOIN documents d ON c.doc_id = d.id
            ORDER BY d.id, c.chunk_index
        """).fetchall()
        conn.close()

        self._chunk_data = [dict(r) for r in rows]

        if self._chunk_data:
            # BM25 使用 jieba 中文分词
            import jieba
            tokenized = [list(jieba.cut(doc["content"])) for doc in self._chunk_data]
            self._bm25 = BM25Plus(tokenized)
            logger.debug(f"BM25 索引已重建: {len(self._chunk_data)} 个文本块")
        else:
            self._bm25 = None

    @property
    def doc_count(self) -> int:
        conn = self._ensure_db()
        count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        conn.close()
        return count

    @property
    def chunk_count(self) -> int:
        conn = self._ensure_db()
        count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        conn.close()
        return count
