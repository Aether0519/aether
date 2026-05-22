"""MiMo API 实现（继承 OpenAICompatibleProvider）"""

from __future__ import annotations

from aether.config import settings
from aether.core.llm.openai_compat import OpenAICompatibleProvider


class MiMoProvider(OpenAICompatibleProvider):
    """MiMo-V2.5 官方 API（OpenAI Chat Completions 兼容）"""

    def __init__(self) -> None:
        super().__init__(
            api_key=settings.mimo_api_key,
            api_base=settings.mimo_api_base,
            model=settings.mimo_model,
            timeout=settings.llm.request_timeout,
            max_retries=settings.llm.max_retries,
        )
