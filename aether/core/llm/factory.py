"""LLM Provider 工厂函数"""

from __future__ import annotations

from aether.core.llm.base import LLMProvider
from aether.core.llm.openai_compat import OpenAICompatibleProvider


def create_provider(provider_id: int | None = None) -> LLMProvider:
    """从数据库读取 provider 配置并实例化。

    Args:
        provider_id: 指定 provider ID。为 None 时使用当前活跃 provider。

    Returns:
        LLMProvider 实例。如果没有配置，fallback 到 MiMoProvider。
    """
    from aether.modules.settings.store import LLMProviderStore

    store = LLMProviderStore()
    p = store.get_active() if provider_id is None else store.get(provider_id)

    if not p:
        # fallback 到 config.yaml 的 MiMo 配置
        from aether.core.llm.mimo import MiMoProvider
        return MiMoProvider()

    return OpenAICompatibleProvider(
        api_key=p.api_key,
        api_base=p.api_base,
        model=p.model,
    )
