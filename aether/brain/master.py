"""MasterBrain 主脑 Agent — 意图识别 + Agent 路由 + 工具调度"""

from __future__ import annotations

import json
from typing import Any

from loguru import logger

from aether.core.agent.base import BaseAgent
from aether.core.agent.tools import ToolDefinition
from aether.core.llm.base import Message

# 意图识别 prompt
INTENT_PROMPT = """你是 Aether 主脑调度器。根据用户输入，判断应该由哪个系统处理。

可用系统:
- assistant: 日常对话、写作、翻译、总结、规划、知识问答
- search: 需要联网搜索获取最新信息（时事、新闻、最新数据、不确定的事实）
- knowledge: 检索本地知识库中的文档
- work: 工作相关文档、流程模板
- info: 行业/财经/技术信息研判
- okr: 目标管理、任务规划
- health: 健康、作息、运动记录

请严格返回 JSON 格式（不要 markdown 代码块）:
{"system": "系统名", "reason": "一句话理由", "query": "如果是 search/knowledge，提供搜索关键词"}

示例:
{"system": "assistant", "reason": "用户需要日常对话"}
{"system": "search", "reason": "用户询问最新新闻", "query": "今日科技新闻"}
{"system": "knowledge", "reason": "用户想检索本地文档", "query": "项目管理方法论"}"""


class MasterBrain(BaseAgent):
    """主脑 Agent：意图识别 → 路由 → 执行 → 汇总"""

    name = "master_brain"
    description = "顶层核心中枢，统筹调度所有子系统"
    system_prompt = "你是 Aether 主脑，全域主脑式 AI 智能生态系统的核心。你负责回答用户的日常问题、对话、写作、知识问答等。用中文回复，简洁有用。"
    _intent_prompt = INTENT_PROMPT

    def __init__(self, llm: Any) -> None:
        super().__init__(llm)
        self._agents: dict[str, BaseAgent] = {}
        self._search_tool: ToolDefinition | None = None

    def register_agent(self, agent: BaseAgent) -> None:
        """注册子 Agent"""
        self._agents[agent.name] = agent
        logger.info(f"注册子 Agent: {agent.name}")

    def register_search_tool(self, tool: ToolDefinition) -> None:
        """注册搜索工具"""
        self._search_tool = tool
        logger.info("注册搜索工具: web_search")

    async def execute(self, task: str, **kwargs: Any) -> str:
        """执行任务：意图识别 → 路由 → 执行"""
        logger.info(f"[主脑] 收到任务: {task}")

        # Step 1: 意图识别
        intent = await self._detect_intent(task)
        system = intent.get("system", "assistant")
        reason = intent.get("reason", "")
        query = intent.get("query", task)

        logger.info(f"[主脑] 意图: {system} | 理由: {reason}")

        # Step 2: 路由执行
        if system == "search" and self._search_tool:
            return await self._handle_search(task, query)

        if system == "knowledge":
            return await self._handle_knowledge(task, query)

        # 非 assistant 的特定子系统，路由过去
        if system != "assistant" and system in self._agents:
            agent = self._agents[system]
            return await agent.execute(query)

        # assistant 或默认：主脑自己回答（带工具能力）
        if self.has_tools:
            return await self.think_with_tools(task)
        return await self.think(task)

    async def _detect_intent(self, task: str) -> dict:
        """用 LLM 识别用户意图"""
        messages = [
            Message(role="system", content=self._intent_prompt),
            Message(role="user", content=task),
        ]

        response = await self.llm.chat(messages, max_tokens=200, temperature=0.1)

        token_tracker.record(
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
            agent_name=self.name,
            model=response.model,
        )

        # 解析 JSON
        content = response.content.strip()
        # 处理可能的 markdown 代码块
        if content.startswith("```"):
            content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.warning(f"意图识别返回非 JSON: {content}")
            return {"system": "assistant", "reason": "无法解析意图，默认使用 assistant"}

    async def _handle_search(self, original_task: str, query: str) -> str:
        """处理搜索任务：搜索 → 整合结果 → 生成回答"""
        logger.info(f"[主脑] 执行搜索: {query}")

        # 执行搜索
        search_result = await self._search_tool.func(query=query)

        # 用 LLM 整合搜索结果，回答用户问题
        messages = [
            Message(role="system", content=(
                "你是 Aether 主脑。用户提问后，你搜索了互联网，以下是搜索结果。"
                "请根据搜索结果，给用户一个准确、有用的回答。"
                "如果搜索结果不足以回答，如实告知。"
            )),
            Message(role="user", content=(
                f"用户问题: {original_task}\n\n"
                f"搜索结果:\n{search_result}\n\n"
                "请根据以上搜索结果回答用户的问题。"
            )),
        ]

        response = await self.llm.chat(messages)

        token_tracker.record(
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
            agent_name=self.name,
            model=response.model,
        )

        return response.content

    async def _handle_knowledge(self, original_task: str, query: str) -> str:
        """处理知识库查询：RAG 检索 → LLM 生成回答"""
        logger.info(f"[主脑] 知识库查询: {query}")

        try:
            from aether.modules.knowledge.store import KnowledgeStore
            from aether.modules.knowledge.rag import rag_query

            store = KnowledgeStore()
            if store.doc_count == 0:
                return "知识库为空，请先用 `aether kb add` 导入文档。"

            return await rag_query(original_task, self.llm, store)
        except Exception as e:
            logger.error(f"知识库查询失败: {e}")
            return f"知识库查询出错: {e}"


# 需要导入 token_tracker
from aether.core.llm.token import token_tracker
