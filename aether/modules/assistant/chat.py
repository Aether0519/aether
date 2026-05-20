"""全域超级助理 — 统一交互入口（支持工具调用）"""

from __future__ import annotations

from typing import Any

from aether.core.agent.base import BaseAgent


class AssistantAgent(BaseAgent):
    """超级助理 Agent：承接日常对话、写作、总结、规划等任务"""

    name = "assistant"
    description = "全域超级助理，统一交互入口"
    system_prompt = """你是 Aether 超级助理，一个全域主脑式 AI 智能生态系统的统一交互入口。

你的职责：
1. 理解用户意图，完成写作、总结、翻译、规划等日常任务
2. 提供准确、有用、结构化的回答
3. 主动思考用户可能需要的补充信息
4. 保持简洁高效的沟通风格

你具备以下能力：
- 中英文写作与翻译
- 文档总结与提炼
- 任务规划与分解
- 知识问答与解释
- 联网搜索获取最新信息
- 日常对话与建议

请用中文回复，除非用户明确使用英文交流。"""

    async def execute(self, task: str, **kwargs: Any) -> str:
        """执行任务（自动判断是否需要工具）"""
        if self.has_tools:
            return await self.think_with_tools(task)
        return await self.think(task)
