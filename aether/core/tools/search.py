"""联网搜索工具 — 基于 Tavily Search API"""

from __future__ import annotations

import httpx
from loguru import logger

from aether.config import settings
from aether.core.agent.tools import ToolDefinition


async def web_search(query: str, max_results: int = 5) -> str:
    """搜索互联网，返回结果摘要"""
    api_key = settings.tavily_api_key
    if not api_key:
        return "错误：未配置 TAVILY_API_KEY，无法执行搜索"

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "max_results": max_results,
                    "include_answer": True,
                    "search_depth": "basic",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Tavily API 错误: {e.response.status_code}")
            return f"搜索请求失败: HTTP {e.response.status_code}"
        except Exception as e:
            logger.error(f"Tavily 请求异常: {e}")
            return f"搜索请求异常: {e}"

    # 格式化结果
    lines: list[str] = []

    # 优先展示 AI 摘要
    answer = data.get("answer")
    if answer:
        lines.append(f"**AI 摘要:** {answer}\n")

    results = data.get("results", [])
    if not results:
        lines.append("未找到相关结果。")
        return "\n".join(lines)

    lines.append(f"找到 {len(results)} 条结果:\n")
    for i, r in enumerate(results, 1):
        title = r.get("title", "无标题")
        url = r.get("url", "")
        snippet = r.get("content", "")[:200]
        lines.append(f"{i}. **{title}**")
        lines.append(f"   {snippet}")
        lines.append(f"   链接: {url}\n")

    return "\n".join(lines)


# 工具定义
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
