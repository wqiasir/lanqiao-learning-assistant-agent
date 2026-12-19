# -*- coding: utf-8 -*-
"""工具调用记录领域模型（对应 spec 6.3）。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, model_validator

from app.models.enums import ToolCallStatus


class ToolCall(BaseModel):
    """一次工具调用的结构化记录。"""

    tool_call_id: str = Field(..., description="工具调用唯一标识")
    tool_name: str = Field(..., description="工具名，须属于已注册工具集合")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="结构化入参")
    result: Optional[str] = Field(default=None, description="返回结果，可为空")
    status: ToolCallStatus = Field(default=ToolCallStatus.SUCCESS, description="调用状态")
    duration_ms: int = Field(default=0, ge=0, description="调用耗时（毫秒）")

    @model_validator(mode="after")
    def _check_result_status(self) -> "ToolCall":
        """结果为空的调用，状态必须为失败或超时（spec 6.3）。"""
        if not self.result and self.status == ToolCallStatus.SUCCESS:
            raise ValueError("result 为空时 status 不能为 success，应为 failed 或 timeout")
        return self