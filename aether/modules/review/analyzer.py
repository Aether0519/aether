"""自动复盘与优化建议 — LLM 分析"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aether.core.llm.base import LLMProvider


def build_review_prompt(stats: dict) -> str:
    """构建复盘 prompt"""
    cmd_stats = stats.get("command_stats", [])
    feature_stats = stats.get("feature_stats", [])
    error_stats = stats.get("error_stats", [])
    search_stats = stats.get("search_stats", {})
    token_summary = stats.get("token_summary", {})
    daily_activity = stats.get("daily_activity", [])

    # 格式化命令统计
    cmd_text = "\n".join(f"  - {c['name']}: {c['count']} 次" for c in cmd_stats[:10]) or "  无数据"
    feature_text = "\n".join(f"  - {f['name']}: {f['count']} 次" for f in feature_stats[:10]) or "  无数据"
    error_text = "\n".join(f"  - {e['name']}: {e['count']} 次 ({e['detail'][:50]})" for e in error_stats[:5]) or "  无错误"

    # 搜索统计
    search_text = f"  总搜索次数: {search_stats.get('total', 0)}"
    if search_stats.get("top_queries"):
        search_text += "\n  热门搜索:\n" + "\n".join(f"    - {q['name']}: {q['count']} 次" for q in search_stats["top_queries"])

    # Token 统计
    token_text = f"  总消耗: {token_summary.get('total', 0):,} tokens ({token_summary.get('requests', 0)} 次请求)"
    if token_summary.get("by_agent"):
        token_text += "\n  按 Agent:\n" + "\n".join(f"    - {a['name']}: {a['tokens']:,} tokens ({a['requests']} 次)" for a in token_summary["by_agent"])

    # 每日活动
    daily_text = "\n".join(f"  - {d['date']}: {d['total']} 次操作 (命令:{d['commands']} 功能:{d['features']} 搜索:{d['searches']} 错误:{d['errors']})" for d in daily_activity) or "  无数据"

    return f"""你是 Aether 系统的自我分析引擎。请根据以下运行数据，生成一份简洁的复盘报告。

## 命令使用统计
{cmd_text}

## 功能使用统计
{feature_text}

## 错误统计
{error_text}

## 搜索使用
{search_text}

## Token 消耗
{token_text}

## 每日活动量
{daily_text}

请按以下格式输出：

### 📊 使用概况
（2-3 句话总结使用模式）

### ✅ 做得好的地方
（列出 2-3 个亮点）

### ⚠️ 需要关注的问题
（列出 2-3 个问题或风险）

### 💡 优化建议
（给出 3-5 条具体可执行的建议）

保持简洁，用中文回复。"""


async def generate_review(stats: dict, llm: LLMProvider) -> str:
    """生成复盘报告"""
    from aether.core.llm.base import Message
    prompt = build_review_prompt(stats)
    messages = [Message(role="user", content=prompt)]

    result = ""
    async for chunk in llm.chat_stream(messages):
        result += chunk
    return result


def build_suggest_prompt(stats: dict) -> str:
    """构建优化建议 prompt"""
    cmd_stats = stats.get("command_stats", [])
    feature_stats = stats.get("feature_stats", [])
    error_stats = stats.get("error_stats", [])

    cmd_text = "\n".join(f"  - {c['name']}: {c['count']} 次" for c in cmd_stats[:10]) or "  无数据"
    error_text = "\n".join(f"  - {e['name']}: {e['count']} 次" for e in error_stats[:5]) or "  无错误"

    return f"""你是 Aether 系统的优化顾问。根据以下使用数据，给出针对性的优化建议。

## 高频命令
{cmd_text}

## 错误记录
{error_text}

请给出 5-8 条具体可执行的优化建议，涵盖：
1. 工作流优化（如何更高效地使用系统）
2. 功能改进建议（哪些功能可以增强）
3. 使用习惯建议（用户可以怎么调整使用方式）

每条建议用一句话描述，加上具体原因。用中文回复。"""


async def generate_suggestions(stats: dict, llm: LLMProvider) -> str:
    """生成优化建议"""
    from aether.core.llm.base import Message
    prompt = build_suggest_prompt(stats)
    messages = [Message(role="user", content=prompt)]

    result = ""
    async for chunk in llm.chat_stream(messages):
        result += chunk
    return result
