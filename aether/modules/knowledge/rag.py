"""RAG 检索链 — BM25 检索 + LLM 生成回答"""

from __future__ import annotations

from loguru import logger

from aether.core.llm.base import LLMProvider, Message
from aether.core.llm.token import token_tracker
from aether.modules.knowledge.store import KnowledgeStore, SearchResult


async def rag_query(
    question: str,
    llm: LLMProvider,
    store: KnowledgeStore,
    top_k: int = 5,
    para_filter: str | None = None,
) -> str:
    """RAG 流程：检索知识库 → 构建 prompt → LLM 生成回答"""

    # Step 1: 检索相关文本块
    results = store.search(question, top_k=top_k, para_filter=para_filter)

    if not results:
        return "知识库中没有找到相关内容。请先用 `aether kb add` 导入文档。"

    # Step 2: 构建上下文
    context_parts: list[str] = []
    sources: list[str] = []
    for i, r in enumerate(results, 1):
        context_parts.append(f"[{i}] 来源: {r.doc_title}\n{r.content}")
        if r.doc_title not in sources:
            sources.append(r.doc_title)

    context = "\n\n---\n\n".join(context_parts)

    # Step 3: LLM 生成回答
    messages = [
        Message(role="system", content=(
            "你是 Aether 知识库助手。根据以下检索到的参考资料回答用户问题。\n"
            "规则：\n"
            "1. 只基于提供的资料回答，不要编造\n"
            "2. 如果资料不足以回答，如实告知\n"
            "3. 回答末尾标注引用来源\n"
            "4. 简洁准确，不要废话"
        )),
        Message(role="user", content=(
            f"参考资料:\n\n{context}\n\n"
            f"用户问题: {question}\n\n"
            "请根据以上资料回答。"
        )),
    ]

    response = await llm.chat(messages)
    token_tracker.record(
        response.usage.prompt_tokens,
        response.usage.completion_tokens,
        agent_name="knowledge_rag",
    )

    logger.info(f"RAG 查询完成: {question[:50]}... | 引用 {len(sources)} 个来源")
    return response.content


def format_search_results(results: list[SearchResult]) -> str:
    """格式化搜索结果为可读文本"""
    if not results:
        return "未找到相关结果。"

    lines: list[str] = []
    for i, r in enumerate(results, 1):
        para_tag = f"[{r.para_category}]" if r.para_category else ""
        lines.append(f"{i}. {r.doc_title} {para_tag} (相关度: {r.score:.2f})")
        # 截取前 200 字符
        preview = r.content[:200].replace("\n", " ")
        lines.append(f"   {preview}...")
        lines.append("")

    return "\n".join(lines)
