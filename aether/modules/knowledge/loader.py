"""文档加载器 — 支持 PDF/Markdown/TXT/网页 + 文件夹扫描"""

from __future__ import annotations

import os
from pathlib import Path

from loguru import logger

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".text", ".log", ".pdf"}


def scan_folder(folder: str | Path) -> list[Path]:
    """扫描文件夹，返回所有支持的文档路径"""
    folder = Path(folder)
    if not folder.is_dir():
        return []

    files: list[Path] = []
    for f in sorted(folder.rglob("*")):
        if f.is_file() and f.suffix.lower() in SUPPORTED_SUFFIXES and not f.name.startswith("."):
            files.append(f)
    return files


def load_file(path: str | Path) -> str:
    """加载本地文件，返回纯文本"""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {path}")

    suffix = path.suffix.lower()
    logger.info(f"加载文件: {path.name} ({suffix})")

    if suffix == ".pdf":
        return _load_pdf(path)
    elif suffix in (".md", ".markdown"):
        return _load_text(path)
    elif suffix in (".txt", ".text", ".log"):
        return _load_text(path)
    else:
        # 尝试当纯文本读取
        return _load_text(path)


def _load_text(path: Path) -> str:
    """读取纯文本文件"""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gbk", errors="replace")


def _load_pdf(path: Path) -> str:
    """读取 PDF 文件"""
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        raise ImportError("需要安装 PyPDF2: uv add pypdf2")

    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n\n".join(pages)


async def load_url(url: str) -> str:
    """用 Jina Reader 加载网页内容"""
    import httpx

    jina_url = f"https://r.jina.ai/{url}"
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(jina_url, headers={"Accept": "text/plain"})
            resp.raise_for_status()
            content = resp.text
    except Exception as e:
        logger.error(f"网页加载失败: {e}")
        raise

    # 截断过长内容
    max_chars = 50000
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n... (内容已截断)"
        logger.warning(f"网页内容过长，已截断到 {max_chars} 字符")

    return content
