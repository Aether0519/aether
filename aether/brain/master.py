"""MasterBrain 主脑 Agent — 顶层核心中枢"""

from __future__ import annotations

from typing import Any

from loguru import logger

from aether.core.agent.base import BaseAgent


class MasterBrain(BaseAgent):
    """主脑 Agent：统筹调度所有子系统"""

    name = "master_brain"
    description = "顶层核心中枢，统筹调度所有子系统"
    system_prompt = """你是 Aether 主脑，一个全域主脑式 AI 智能生态系统的核心调度器。

你的职责：
1. 理解用户意图，判断应该由哪个子系统处理
2. 分解复杂任务为子任务，分配给对应的 Agent
3. 汇总各 Agent 的执行结果，给出最终响应
4. 管理任务优先级和资源分配

当前可用子系统：
- knowledge: 超级知识库（文档检索、知识问答）
- work: 工作知识库（工作文档、流程模板）
- info: 全域信息研判（新闻采集、趋势分析）
- okr: OKR 目标管理（目标拆解、进度跟踪）
- health: 健康管理（作息、运动、情绪记录）
- assistant: 超级助理（写作、总结、日常交互）

请根据用户输入，选择最合适的处理方式。如果需要多个子系统协作，按依赖顺序执行。"""

    def __init__(self, llm: Any) -> None:
        super().__init__(llm)
        self._agents: dict[str, BaseAgent] = {}

    def register_agent(self, agent: BaseAgent) -> None:
        """注册子 Agent"""
        self._agents[agent.name] = agent
        logger.info(f"注册子 Agent: {agent.name}")

    async def execute(self, task: str, **kwargs: Any) -> str:
        """执行任务：先判断意图，再分发"""
        # Phase 2 实现完整调度逻辑
        logger.info(f"[主脑] 收到任务: {task}")
        response = await self.think(task)
        return response
