"""任务调度器"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Any

from loguru import logger


class Priority(IntEnum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


@dataclass
class Task:
    """任务定义"""
    id: str
    name: str
    payload: Any
    priority: Priority = Priority.NORMAL
    created_at: datetime = field(default_factory=datetime.now)
    status: str = "pending"
    result: Any = None
    error: str | None = None
    retries: int = 0
    max_retries: int = 3


class TaskScheduler:
    """任务队列与调度器"""

    def __init__(self, max_concurrent: int = 5) -> None:
        self._queue: asyncio.PriorityQueue[tuple[int, Task]] = asyncio.PriorityQueue()
        self._max_concurrent = max_concurrent
        self._running: dict[str, Task] = {}

    async def submit(self, task: Task) -> None:
        """提交任务"""
        await self._queue.put((task.priority, task))
        logger.info(f"任务入队: {task.name} (优先级: {task.priority.name})")

    async def get_next(self) -> Task | None:
        """获取下一个待执行任务"""
        if self._queue.empty():
            return None
        _, task = await self._queue.get()
        return task

    @property
    def pending_count(self) -> int:
        return self._queue.qsize()

    @property
    def running_count(self) -> int:
        return len(self._running)
