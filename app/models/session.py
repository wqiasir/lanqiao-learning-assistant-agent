# -*- coding: utf-8 -*-
"""会话领域模型（对应 spec 6.1）。"""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.models.enums import SessionStatus


def _utcnow() -> datetime:
    """返回带时区的当前时间。"""
    return datetime.now(timezone.utc)


class Session(BaseModel):
    """一次连续对话的上下文集合。"""

    session_id: str = Field(..., description="会话唯一标识，全局非空")
    created_at: datetime = Field(default_factory=_utcnow, description="会话创建时刻")
    status: SessionStatus = Field(default=SessionStatus.ACTIVE, description="会话状态")
    bound_template_id: str = Field(default="default", description="当前绑定的提示词模板标识")
    custom_title: str = Field(default="", max_length=80, description="用户自定义会话名称")
    pinned: bool = Field(default=False, description="是否置顶")
    first_user_summary: str = Field(
        default="", description="首次用户输入摘要，用于会话文件命名（语义可读）"
    )