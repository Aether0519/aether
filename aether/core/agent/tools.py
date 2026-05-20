"""工具调用框架 — 支持 OpenAI Function Calling 格式"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from loguru import logger


@dataclass
class ToolCall:
    """LLM 返回的工具调用请求"""
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ToolResult:
    """工具执行结果"""
    tool_call_id: str
    name: str
    output: str
    success: bool = True


@dataclass
class ToolDefinition:
    """工具定义"""
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema 格式
    func: Callable[..., Any]

    def to_openai_tool(self) -> dict:
        """转为 OpenAI function calling 格式"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """工具注册中心"""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool
        logger.debug(f"工具注册: {tool.name}")

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def to_openai_tools(self) -> list[dict]:
        """导出为 OpenAI tools 格式"""
        return [t.to_openai_tool() for t in self._tools.values()]

    def has_tools(self) -> bool:
        return len(self._tools) > 0


class ToolExecutor:
    """工具执行器：解析 LLM 的 tool_calls → 执行 → 返回结果"""

    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    async def execute(self, tool_calls: list[ToolCall]) -> list[ToolResult]:
        """执行一批工具调用"""
        results: list[ToolResult] = []
        for tc in tool_calls:
            tool = self._registry.get(tc.name)
            if not tool:
                results.append(ToolResult(
                    tool_call_id=tc.id,
                    name=tc.name,
                    output=f"错误：未知工具 '{tc.name}'",
                    success=False,
                ))
                continue

            try:
                logger.info(f"执行工具: {tc.name}({tc.arguments})")
                if asyncio_iscoroutinefunction(tool.func):
                    import asyncio
                    output = await tool.func(**tc.arguments)
                else:
                    output = tool.func(**tc.arguments)

                results.append(ToolResult(
                    tool_call_id=tc.id,
                    name=tc.name,
                    output=str(output),
                    success=True,
                ))
                logger.debug(f"工具 {tc.name} 执行成功")
            except Exception as e:
                logger.warning(f"工具 {tc.name} 执行失败: {e}")
                results.append(ToolResult(
                    tool_call_id=tc.id,
                    name=tc.name,
                    output=f"执行错误: {e}",
                    success=False,
                ))

        return results


def asyncio_iscoroutinefunction(func: Callable) -> bool:
    """判断是否为异步函数"""
    import asyncio
    return asyncio.iscoroutinefunction(func)


# 全局注册中心
tool_registry = ToolRegistry()
