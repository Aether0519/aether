"""Token 消耗追踪"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class TokenTracker:
    """Token 消耗统计"""

    total_prompt: int = 0
    total_completion: int = 0
    total_tokens: int = 0
    request_count: int = 0
    history: list[dict] = field(default_factory=list)

    def record(self, prompt_tokens: int, completion_tokens: int) -> None:
        self.total_prompt += prompt_tokens
        self.total_completion += completion_tokens
        self.total_tokens += prompt_tokens + completion_tokens
        self.request_count += 1
        self.history.append({
            "timestamp": datetime.now().isoformat(),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total": prompt_tokens + completion_tokens,
        })

    @property
    def summary(self) -> str:
        return (
            f"请求次数: {self.request_count} | "
            f"输入 Token: {self.total_prompt:,} | "
            f"输出 Token: {self.total_completion:,} | "
            f"总计: {self.total_tokens:,}"
        )


# 全局追踪器
token_tracker = TokenTracker()
