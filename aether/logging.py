"""日志配置"""

import sys

from loguru import logger

from aether.config import settings, AETHER_HOME


def setup_logging() -> None:
    """初始化 loguru 日志"""
    logger.remove()

    # 控制台输出
    logger.add(
        sys.stderr,
        level=settings.aether_log_level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        colorize=True,
    )

    # 文件输出
    log_dir = AETHER_HOME / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_dir / "aether_{time:YYYY-MM-DD}.log",
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation=settings.logging.rotation,
        retention=settings.logging.retention,
        encoding="utf-8",
    )


setup_logging()
