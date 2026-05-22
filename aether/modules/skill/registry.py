"""Skill 注册表 — 将 Skill 转换为 Agent 可用的工具/角色"""

from __future__ import annotations

import importlib
from typing import Any, Callable

from loguru import logger

from aether.core.agent.tools import ToolDefinition
from aether.modules.skill.loader import SkillDef, list_installed_skills


class SkillRegistry:
    """Skill 注册表"""

    def __init__(self):
        self._skills: dict[str, SkillDef] = {}
        self._loaded_funcs: dict[str, Callable] = {}

    def load_all(self) -> None:
        """加载所有已安装的 Skill"""
        for skill in list_installed_skills():
            self._skills[skill.name] = skill
        logger.info(f"已加载 {len(self._skills)} 个 Skill")

    def get_skill(self, name: str) -> SkillDef | None:
        return self._skills.get(name)

    def list_skills(self) -> list[SkillDef]:
        return list(self._skills.values())

    def get_tools(self) -> list[ToolDefinition]:
        """获取所有 tool 类型 Skill 的工具定义"""
        tools = []
        for skill in self._skills.values():
            if skill.skill_type == "tool":
                for tool_def in skill.tools:
                    func = self._resolve_func(tool_def.func_path)
                    if func:
                        tools.append(ToolDefinition(
                            name=tool_def.name,
                            description=tool_def.description,
                            parameters=tool_def.parameters,
                            func=func,
                        ))
        return tools

    def get_agent_prompt(self, name: str) -> str | None:
        """获取 agent 类型 Skill 的 system prompt"""
        skill = self._skills.get(name)
        if skill and skill.skill_type == "agent":
            return skill.system_prompt
        return None

    def get_workflows(self) -> list[SkillDef]:
        """获取所有 workflow 类型 Skill"""
        return [s for s in self._skills.values() if s.skill_type == "workflow"]

    def _resolve_func(self, func_path: str) -> Callable | None:
        """解析函数路径，如 'module.path:function_name'"""
        if not func_path:
            return None

        if func_path in self._loaded_funcs:
            return self._loaded_funcs[func_path]

        try:
            module_path, func_name = func_path.rsplit(":", 1)
            module = importlib.import_module(module_path)
            func = getattr(module, func_name)
            self._loaded_funcs[func_path] = func
            return func
        except (ValueError, ImportError, AttributeError) as e:
            logger.warning(f"无法加载函数 {func_path}: {e}")
            return None


# 全局注册表
skill_registry = SkillRegistry()
