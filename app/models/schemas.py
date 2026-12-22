# -*- coding: utf-8 -*-
"""接口请求/响应出入参模型（对应 design 2.2.2 接口清单）。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.models.enums import SessionStatus, ToolCallStatus


# ===== 问答 =====
class ApiConfig(BaseModel):
    """可选的浏览器端 OpenAI 兼容接口配置。"""

    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None


class DocumentContext(BaseModel):
    """仅注入本轮问答的临时 PDF 正文。"""

    filename: str
    content: str = Field(..., max_length=50_000)

class ChatRequest(BaseModel):
    """问答请求。"""

    session_id: str = Field(..., description="已存在的会话标识")
    message: str = Field(..., description="用户问题文本")
    template_id: Optional[str] = Field(default=None, description="可选：临时指定提示词模板")
    stream: bool = Field(default=False, description="是否以 SSE 流式返回过程")
    document_context: Optional[DocumentContext] = None
    api_config: Optional[ApiConfig] = None


class ToolCallView(BaseModel):
    """返回给前端的工具调用记录视图。"""

    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[str] = None
    status: ToolCallStatus = ToolCallStatus.SUCCESS
    duration_ms: int = 0


class ChatResponse(BaseModel):
    """问答响应数据体。"""

    session_id: str
    answer: str
    thinking: List[str] = Field(default_factory=list)
    tool_calls: List[ToolCallView] = Field(default_factory=list)


# ===== 会话 =====
class SessionResponse(BaseModel):
    """新建会话 / 切换模板响应。"""

    session_id: str
    created_at: str
    status: SessionStatus


class ClearResponse(BaseModel):
    """清空历史响应。"""

    session_id: str
    status: str


class SessionSummary(BaseModel):
    """会话列表项摘要。"""

    session_id: str
    title: str = ""
    created_at: str
    status: SessionStatus


class SessionListResponse(BaseModel):
    """会话列表响应。"""

    items: List[SessionSummary] = Field(default_factory=list)


class SessionMessageItem(BaseModel):
    """会话详情中的单条消息。"""

    role: str
    content: str
    timestamp: str
    tool_call: Optional[ToolCallView] = None


class SessionDetailResponse(BaseModel):
    """会话详情响应。"""

    session_id: str
    status: SessionStatus
    messages: List[SessionMessageItem] = Field(default_factory=list)


# ===== 模板 =====
class TemplateItem(BaseModel):
    """模板列表项。"""

    template_id: str
    name: str
    role_summary: str = ""
    is_default: bool = False


class TemplateListResponse(BaseModel):
    """模板列表响应。"""

    items: List[TemplateItem] = Field(default_factory=list)


class SwitchTemplateRequest(BaseModel):
    """切换模板请求。"""

    template_id: str


# ===== 系统 =====
class HealthResponse(BaseModel):
    """健康检查响应。"""

    status: str
    llm_available: bool = False