# -*- coding: utf-8 -*-
"""结构化日志工具：统一格式，携带 session_id / event_type 字段（对应 design 2.1.2）。"""
from __future__ import annotations

import logging
import sys
from typing import Optional

_LOG_FORMAT = (
    "%(asctime)s | %(levelname)s | session=%(session_id)s | "
    "event=%(event_type)s | %(name)s | %(message)s"
)


class _ContextFilter(logging.Filter):
    """为日志记录补齐 session_id / event_type 字段，避免格式化缺字段报错。"""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003 - 覆写基类方法名
        if not hasattr(record, "session_id"):
            record.session_id = "-"
        if not hasattr(record, "event_type"):
            record.event_type = "-"
        return True


def get_logger(name: str = "app") -> logging.Logger:
    """获取带统一格式与上下文字段的 logger（幂等创建）。"""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(_LOG_FORMAT))
        handler.addFilter(_ContextFilter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def log_event(
    logger: logging.Logger,
    level: int,
    event_type: str,
    message: str,
    session_id: Optional[str] = None,
) -> None:
    """记录带事件类型与会话标识的结构化日志；调用方需保证 message 已脱敏。"""
    logger.log(
        level,
        message,
        extra={"event_type": event_type, "session_id": session_id or "-"},
    )