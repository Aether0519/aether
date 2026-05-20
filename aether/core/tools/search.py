"""联网搜索工具 — DuckDuckGo 搜索 + Jina Reader 网页阅读，无需 API Key"""

from __future__ import annotations

import httpx
from loguru import logger

from aether.core.agent.tools import ToolDefinition


async def web_search(query: str, max_results: int = 5) -> str:
    """用 DuckDuckGo 搜索互联网，返回结果摘要"""
    try:
        from ddgs import DDGS
    except ImportError:
        return "错误：未安装 ddgs，请运行 uv sync"

    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
    except Exception as e:
        logger.error(f"DuckDuckGo 搜索失败: {e}")
        return f"搜索失败: {e}"

    if not results:
        return "未找到相关结果。"

    lines = [f"找到 {len(results)} 条结果:\n"]
    for i, r in enumerate(results, 1):
        title = r.get("title", "无标题")
        body = r.get("body", "")[:300]
        href = r.get("href", "")
        lines.append(f"{i}. **{title}**")
        lines.append(f"   {body}")
        lines.append(f"   链接: {href}\n")

    return "\n".join(lines)


async def read_webpage(url: str) -> str:
    """用 Jina Reader 读取网页内容，转为可读文本（免费，无需 Key）"""
    jina_url = f"https://r.jina.ai/{url}"

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(
                jina_url,
                headers={"Accept": "text/plain"},
            )
            resp.raise_for_status()
            content = resp.text
    except Exception as e:
        logger.error(f"Jina Reader 失败: {e}")
        return f"网页读取失败: {e}"

    max_chars = 5000
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n... (内容已截断)"

    return content


# === 工具定义 ===

web_search_tool = ToolDefinition(
    name="web_search",
    description="搜索互联网获取最新信息。当你需要回答关于时事、新闻、最新数据、或者你不确定的事实时使用。",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索关键词",
            },
            "max_results": {
                "type": "integer",
                "description": "返回结果数量，默认 5",
                "default": 5,
            },
        },
        "required": ["query"],
    },
    func=web_search,
)

read_webpage_tool = ToolDefinition(
    name="read_webpage",
    description="读取指定 URL 的网页内容。当你需要深入阅读某个网页的详细信息时使用。",
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "要读取的网页 URL",
            },
        },
        "required": ["url"],
    },
    func=read_webpage,
)
