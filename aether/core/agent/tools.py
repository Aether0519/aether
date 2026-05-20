"""工具调用框架 — Prompt 驱动，不依赖原生 Function Calling"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from loguru import logger


@dataclass
class ToolCall:
    """工具调用请求（从 LLM 输出解析）"""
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
    parameters: dict[str, Any]
    func: Callable[..., Any]

    def to_prompt_block(self) -> str:
        """转为 prompt 中的工具描述文本"""
        params_desc = []
        props = self.parameters.get("properties", {})
        required = self.parameters.get("required", [])
        for param_name, param_info in props.items():
            req = "（必填）" if param_name in required else "（可选）"
            default = param_info.get("default", "")
            default_str = f"，默认 {default}" if default else ""
            params_desc.append(f'  - {param_name}: {param_info.get("description", "")}{req}{default_str}')

        return (
            f'工具: {self.name}\n'
            f'说明: {self.description}\n'
            f'参数:\n' + "\n".join(params_desc)
        )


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

    def has_tools(self) -> bool:
        return len(self._tools) > 0

    def to_tools_prompt(self) -> str:
        """导出工具列表为 prompt 文本，教 LLM 如何调用工具"""
        if not self.has_tools():
            return ""

        blocks = [t.to_prompt_block() for t in self._tools.values()]
        tools_text = "\n\n".join(blocks)

        return f"""你可以使用以下工具：

{tools_text}

当你需要使用工具时，请在回答中插入以下 JSON 块（不要用 markdown 代码块包裹）：

{{"tool_call": "工具名", "args": {{"参数名": "参数值"}}}}

重要规则：
1. 每次只调用一个工具
2. 工具调用的 JSON 必须独占一行
3. 等工具返回结果后再继续回答
4. 不要编造工具返回的结果"""


class ToolExecutor:
    """工具执行器"""

    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    def parse_tool_call(self, text: str) -> ToolCall | None:
        """从 LLM 输出中解析工具调用 JSON"""
        # 查找 {"tool_call": ...} 模式
        try:
            # 尝试逐行查找
            for line in text.split("\n"):
                line = line.strip()
                if line.startswith('{"tool_call"'):
                    data = json.loads(line)
                    return ToolCall(
                        id="auto",
                        name=data["tool_call"],
                        arguments=data.get("args", {}),
                    )
        except (json.JSONDecodeError, KeyError):
            pass
        return None

    async def execute(self, tool_call: ToolCall) -> ToolResult:
        """执行单个工具调用"""
        tool = self._registry.get(tool_call.name)
        if not tool:
            return ToolResult(
                tool_call_id=tool_call.id,
                name=tool_call.name,
                output=f"错误：未知工具 '{tool_call.name}'",
                success=False,
            )

        try:
            logger.info(f"执行工具: {tool_call.name}({tool_call.arguments})")

            import asyncio
            if asyncio.iscoroutinefunction(tool.func):
                output = await tool.func(**tool_call.arguments)
            else:
                output = tool.func(**tool_call.arguments)

            logger.debug(f"工具 {tool_call.name} 执行成功")
            return ToolResult(
                tool_call_id=tool_call.id,
                name=tool_call.name,
                output=str(output),
                success=True,
            )
        except Exception as e:
            logger.warning(f"工具 {tool_call.name} 执行失败: {e}")
            return ToolResult(
                tool_call_id=tool_call.id,
                name=tool_call.name,
                output=f"执行错误: {e}",
                success=False,
            )


# 全局注册中心
tool_registry = ToolRegistry()
