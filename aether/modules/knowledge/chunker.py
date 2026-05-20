"""文本分块器"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TextChunk:
    """文本块"""
    content: str
    source: str  # 来源标识（文件名或 URL）
    index: int   # 块序号


def chunk_text(
    text: str,
    source: str = "",
    chunk_size: int = 500,
    overlap: int = 100,
) -> list[TextChunk]:
    """将文本分块

    策略：
    1. 先按段落（双换行）分割
    2. 段落过长时，按 chunk_size 切分，带 overlap 重叠
    3. 段落过短时，合并相邻段落
    """
    # 按段落分割
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks: list[TextChunk] = []
    current = ""
    chunk_index = 0

    for para in paragraphs:
        # 段落太长，需要切分
        if len(para) > chunk_size:
            # 先把当前积累的文本保存
            if current:
                chunks.append(TextChunk(content=current.strip(), source=source, index=chunk_index))
                chunk_index += 1
                current = ""

            # 切分长段落
            sub_chunks = _split_long_text(para, chunk_size, overlap)
            for sc in sub_chunks:
                chunks.append(TextChunk(content=sc, source=source, index=chunk_index))
                chunk_index += 1
            continue

        # 合并短段落
        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}" if current else para
        else:
            if current:
                chunks.append(TextChunk(content=current.strip(), source=source, index=chunk_index))
                chunk_index += 1
            current = para

    # 最后一块
    if current.strip():
        chunks.append(TextChunk(content=current.strip(), source=source, index=chunk_index))

    return chunks


def _split_long_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """按固定长度切分长文本，带重叠"""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start = end - overlap
    return chunks
