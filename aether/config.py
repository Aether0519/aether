"""配置管理"""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings

AETHER_HOME = Path(os.getenv("AETHER_HOME", Path.home() / "aether"))


class LLMConfig(BaseModel):
    provider: str = "mimo"
    model: str = "mimo-v2.5-pro"
    max_tokens: int = 4096
    temperature: float = 0.7
    max_context_window: int = 1_000_000
    request_timeout: float = 120.0
    max_retries: int = 3


class KnowledgeConfig(BaseModel):
    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k: int = 5


class SchedulerConfig(BaseModel):
    timezone: str = "Asia/Shanghai"
    max_concurrent_tasks: int = 5


class LoggingConfig(BaseModel):
    level: str = "INFO"
    rotation: str = "10 MB"
    retention: str = "30 days"


class AppConfig(BaseModel):
    name: str = "Aether・以太全域主脑中枢"
    version: str = "0.1.0"


class Settings(BaseSettings):
    """全局配置，优先读环境变量，fallback 到 config.yaml"""

    mimo_api_key: str = ""
    mimo_api_base: str = "https://token-plan-cn.xiaomimimo.com/v1"
    mimo_model: str = "mimo-v2.5-pro"
    tavily_api_key: str = ""
    aether_home: Path = AETHER_HOME
    aether_log_level: str = "INFO"

    app: AppConfig = AppConfig()
    llm: LLMConfig = LLMConfig()
    knowledge: KnowledgeConfig = KnowledgeConfig()
    scheduler: SchedulerConfig = SchedulerConfig()
    logging: LoggingConfig = LoggingConfig()

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


def load_config() -> Settings:
    """加载配置：先读 config.yaml，再用环境变量覆盖"""
    config_path = AETHER_HOME / "config.yaml"
    yaml_data: dict = {}

    if config_path.exists():
        with open(config_path) as f:
            yaml_data = yaml.safe_load(f) or {}

    # 把 yaml 的嵌套结构平铺到 Settings 的字段
    settings_kwargs: dict = {}
    for section in ("app", "llm", "knowledge", "scheduler", "logging"):
        if section in yaml_data:
            settings_kwargs[section] = yaml_data[section]

    return Settings(**settings_kwargs)


settings = load_config()
