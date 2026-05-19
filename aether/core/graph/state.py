"""LangGraph 状态图定义"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AetherState:
    """Aether 全局状态，所有 Agent 共享"""

    # 任务相关
    task: str = ""
    task_id: str = ""
    priority: int = 0

    # 执行结果
    result: str = ""
    error: str = ""

    # Agent 上下文
    current_agent: str = ""
    agent_outputs: dict[str, str] = field(default_factory=dict)

    # 元数据
    metadata: dict[str, Any] = field(default_factory=dict)

    def set_result(self, agent_name: str, result: str) -> None:
        self.agent_outputs[agent_name] = result
        self.result = result

    def get_result(self, agent_name: str) -> str:
        return self.agent_outputs.get(agent_name, "")
