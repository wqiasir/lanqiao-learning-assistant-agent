# -*- coding: utf-8 -*-
"""提示词模板领域模型（对应 spec 6.4）。"""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class PromptTemplate(BaseModel):
    """可查看、可选择、可切换的提示词模板。"""

    template_id: str = Field(..., description="模板唯一标识")
    name: str = Field(..., description="模板名称，用于展示与选择")
    role_setting: str = Field(..., description="角色设定，描述学习助手身份与语气")
    constraints: List[str] = Field(
        default_factory=list, description="回答约束（须包含幻觉抑制等条目）"
    )
    is_default: bool = Field(default=False, description="是否为默认模板，同一时刻至多一个")