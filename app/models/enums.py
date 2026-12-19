# -*- coding: utf-8 -*-
"""领域枚举定义（对应 design 2.3.2 与 spec 第 6 章数据约束）。"""
from __future__ import annotations

from enum import Enum


class SessionStatus(str, Enum):
    """会话状态。"""

    ACTIVE = "active"
    CLEARED = "cleared"


class MessageRole(str, Enum):
    """消息角色。"""

    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    SYSTEM = "system"


class ToolCallStatus(str, Enum):
    """工具调用状态。"""

    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"


class DocFormat(str, Enum):
    """知识库文档格式。"""

    MARKDOWN = "markdown"
    TXT = "txt"