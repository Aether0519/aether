"""Skill 加载器 — 从 YAML 文件加载 Skill 定义"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml
from loguru import logger

from aether.config import AETHER_HOME

SKILLS_DIR = AETHER_HOME / "skills"


@dataclass
class ToolDef:
    """工具定义"""
    name: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)
    func_path: str = ""  # "module.path:function_name"


@dataclass
class SkillDef:
    """Skill 定义"""
    name: str
    description: str
    skill_type: str  # tool / agent / workflow
    version: str = "1.0"
    author: str = ""
    tools: list[ToolDef] = field(default_factory=list)
    system_prompt: str = ""
    schedule: str = ""  # cron 表达式，workflow 类型用
    dependencies: list[str] = field(default_factory=list)
    source: str = ""  # 安装来源


def load_skill_file(path: Path) -> SkillDef:
    """从 YAML 文件加载 Skill 定义"""
    if not path.exists():
        raise FileNotFoundError(f"Skill 文件不存在: {path}")

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Skill 文件格式错误: {path}")

    # 解析 tools
    tools = []
    for t in data.get("tools", []):
        tools.append(ToolDef(
            name=t["name"],
            description=t.get("description", ""),
            parameters=t.get("parameters", {}),
            func_path=t.get("func", ""),
        ))

    skill = SkillDef(
        name=data["name"],
        description=data.get("description", ""),
        skill_type=data.get("type", "tool"),
        version=data.get("version", "1.0"),
        author=data.get("author", ""),
        tools=tools,
        system_prompt=data.get("system_prompt", ""),
        schedule=data.get("schedule", ""),
        dependencies=data.get("dependencies", []),
        source=str(path),
    )

    # 验证
    if skill.skill_type not in ("tool", "agent", "workflow"):
        raise ValueError(f"无效的 skill type: {skill.skill_type}，可选: tool/agent/workflow")

    return skill


def install_skill(source: str, name: str | None = None) -> SkillDef:
    """安装 Skill（从本地路径或 URL）"""
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)

    if source.startswith("http://") or source.startswith("https://"):
        # 从 URL 下载
        skill = _install_from_url(source, name)
    else:
        # 从本地文件
        skill = _install_from_file(Path(source), name)

    logger.info(f"已安装 Skill: {skill.name} (type={skill.skill_type})")
    return skill


def _install_from_file(path: Path, name: str | None = None) -> SkillDef:
    """从本地文件安装"""
    path = Path(path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {path}")

    skill = load_skill_file(path)
    if name:
        skill.name = name

    # 复制到 skills 目录
    dest = SKILLS_DIR / f"{skill.name}.yaml"
    shutil.copy2(path, dest)
    skill.source = str(dest)
    return skill


def _install_from_url(url: str, name: str | None = None) -> SkillDef:
    """从 URL 下载安装"""
    resp = httpx.get(url, timeout=15.0, follow_redirects=True)
    resp.raise_for_status()

    content = resp.text
    data = yaml.safe_load(content)
    if not isinstance(data, dict):
        raise ValueError("URL 返回的内容不是有效的 Skill YAML")

    skill_name = name or data.get("name", url.split("/")[-1].replace(".yaml", "").replace(".yml", ""))
    dest = SKILLS_DIR / f"{skill_name}.yaml"
    dest.write_text(content, encoding="utf-8")

    skill = load_skill_file(dest)
    if name:
        skill.name = name
        # 重命名文件
        new_dest = SKILLS_DIR / f"{name}.yaml"
        if new_dest != dest:
            dest.rename(new_dest)
            skill.source = str(new_dest)

    return skill


def uninstall_skill(name: str) -> bool:
    """卸载 Skill"""
    path = SKILLS_DIR / f"{name}.yaml"
    if path.exists():
        path.unlink()
        logger.info(f"已卸载 Skill: {name}")
        return True
    return False


def list_installed_skills() -> list[SkillDef]:
    """列出所有已安装的 Skill"""
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    skills = []
    for f in sorted(SKILLS_DIR.glob("*.yaml")):
        try:
            skills.append(load_skill_file(f))
        except Exception as e:
            logger.warning(f"加载 Skill 失败: {f.name} - {e}")
    return skills


def get_skill(name: str) -> SkillDef | None:
    """获取指定 Skill"""
    path = SKILLS_DIR / f"{name}.yaml"
    if path.exists():
        return load_skill_file(path)
    return None
