"""ChromaDB 向量数据库封装"""

from __future__ import annotations

from pathlib import Path

from loguru import logger

from aether.config import AETHER_HOME

VECTOR_DIR = AETHER_HOME / "data" / "vectors"


def get_vector_dir() -> Path:
    VECTOR_DIR.mkdir(parents=True, exist_ok=True)
    return VECTOR_DIR


def get_chroma_client():
    """获取 ChromaDB 客户端"""
    import chromadb

    vector_dir = get_vector_dir()
    client = chromadb.PersistentClient(path=str(vector_dir))
    return client


def get_or_create_collection(name: str = "aether_default"):
    """获取或创建集合"""
    client = get_chroma_client()
    collection = client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"},
    )
    logger.info(f"向量集合: {name}, 文档数: {collection.count()}")
    return collection
