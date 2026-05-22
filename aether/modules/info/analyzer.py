"""信息研判 — LLM 摘要 + 深度分析"""

from __future__ import annotations

from typing import Any

from loguru import logger

from aether.core.llm.base import Message
from aether.modules.info.feed import Article, FeedStore


async def summarize_articles(articles: list[Article], llm: Any) -> str:
    """对多篇文章生成每日摘要"""
    if not articles:
        return "今日暂无新文章。"

    # 构建文章列表
    article_texts = []
    for i, a in enumerate(articles[:30], 1):  # 最多 30 篇
        text = a.summary or a.content or "(无摘要)"
        # 截断单篇
        if len(text) > 500:
            text = text[:500] + "..."
        article_texts.append(f"{i}. [{a.title}]({a.url})\n{text}")

    articles_block = "\n\n".join(article_texts)

    messages = [
        Message(role="system", content=(
            "你是 Aether 信息研判助手。请对以下今日信息进行结构化摘要。\n"
            "要求：\n"
            "1. 按主题/行业分类归纳\n"
            "2. 每类提取 2-3 个关键要点\n"
            "3. 标注重要程度（高/中/低）\n"
            "4. 最后给出总体趋势判断\n"
            "用中文回复，使用 Markdown 格式。"
        )),
        Message(role="user", content=f"今日共 {len(articles)} 篇文章：\n\n{articles_block}"),
    ]

    response = await llm.chat(messages, max_tokens=2000)
    return response.content


async def analyze_topic(topic: str, articles: list[Article], llm: Any, search_func=None) -> str:
    """对特定话题做深度研判（结合 RSS 文章 + 联网搜索）"""
    # 收集 RSS 相关文章
    related = [a for a in articles if topic.lower() in (a.title + a.summary + a.content).lower()]
    rss_context = ""
    if related:
        parts = []
        for a in related[:10]:
            text = a.summary or a.content or ""
            if len(text) > 300:
                text = text[:300] + "..."
            parts.append(f"- [{a.title}]({a.url}): {text}")
        rss_context = "\n".join(parts)

    # 联网搜索
    search_context = ""
    if search_func:
        try:
            search_result = await search_func(query=topic)
            if search_result:
                search_context = f"\n\n联网搜索结果:\n{search_result}"
        except Exception as e:
            logger.warning(f"联网搜索失败: {e}")

    # LLM 分析
    context_parts = []
    if rss_context:
        context_parts.append(f"已订阅 RSS 中的相关文章:\n{rss_context}")
    if search_context:
        context_parts.append(search_context)

    context = "\n\n".join(context_parts) if context_parts else "（暂无相关信息源）"

    messages = [
        Message(role="system", content=(
            "你是 Aether 信息研判助手，擅长深度分析和趋势判断。\n"
            "请根据提供的信息源，对用户指定的话题进行深度研判。\n"
            "分析维度：\n"
            "1. 现状概述\n"
            "2. 关键动态（近期重要事件/变化）\n"
            "3. 趋势判断（发展方向、潜在影响）\n"
            "4. 行动建议（如果有参考价值的话）\n"
            "用中文回复，使用 Markdown 格式，标注信息来源。"
        )),
        Message(role="user", content=f"请深度分析话题: {topic}\n\n参考信息:\n{context}"),
    ]

    response = await llm.chat(messages, max_tokens=3000)
    return response.content
