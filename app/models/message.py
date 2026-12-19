# -*- coding: utf-8 -*-
"""消息领域模型（对应 spec 6.2）。"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import MessageRole
from app.models.tool_call import ToolCall


def _utcnow() -> datetime:
    """返回带时区的当前时间。"""
    return datetime.now(timezone.utc)


class Message(BaseModel):
    """会话中的一条消息。"""

    message_id: str = Field(..., description="消息唯一标识")
    role: MessageRole = Field(..., description="消息角色：user/assistant/tool/system")
    content: str = Field(default="", description="消息内容（tool 消息可携带工具结果替代文本）")
    timestamp: datetime = Field(default_factory=_utcnow, description="消息产生时刻")
    tool_call: Optional[ToolCall] = Field(default=None, description="关联的工具调用记录（可选）")