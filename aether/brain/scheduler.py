"""任务调度器 + 巡检调度器"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Any, TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from aether.brain.master import MasterBrain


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


class PatrolScheduler:
    """后台定时巡检调度器"""

    def __init__(self, brain: MasterBrain, interval_minutes: int = 60):
        self.brain = brain
        self.interval = interval_minutes * 60
        self._task: asyncio.Task | None = None
        self._running = False

    async def start(self):
        """启动后台定时巡检"""
        if self._running:
            logger.warning("巡检调度器已在运行")
            return

        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"[主脑] 巡检调度器已启动（每 {self.interval // 60} 分钟）")

    async def stop(self):
        """停止调度器"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("[主脑] 巡检调度器已停止")

    @property
    def is_running(self) -> bool:
        return self._running

    async def _run_loop(self):
        """巡检主循环"""
        while self._running:
            try:
                report = await self.brain.patrol()
                logger.info(f"[主脑] 定时巡检完成: {report.summary}")
            except Exception as e:
                logger.error(f"[主脑] 定时巡检失败: {e}")
            await asyncio.sleep(self.interval)


# 全局调度器实例
_patrol_scheduler: PatrolScheduler | None = None


def get_patrol_scheduler() -> PatrolScheduler | None:
    return _patrol_scheduler


def create_patrol_scheduler(brain: MasterBrain, interval_minutes: int = 60) -> PatrolScheduler:
    global _patrol_scheduler
    _patrol_scheduler = PatrolScheduler(brain, interval_minutes)
    return _patrol_scheduler
