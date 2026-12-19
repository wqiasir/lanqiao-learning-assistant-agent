# -*- coding: utf-8 -*-
"""问答接口（占位实现）。真实 Agent 编排后续实现（对应 spec 5.1 / 5.2）。"""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import get_session_manager, ok
from app.models.schemas import ChatRequest

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
def chat(request: ChatRequest):
    """提交学习问题，返回占位回答；stream=True 时走 SSE 入口骨架。"""
    session_manager = get_session_manager()
    # 会话有效性校验（不存在会抛 SESSION_NOT_FOUND）
    session_manager.get_session(request.session_id)

    if request.stream:
        async def _event_stream():
            yield "event: error\ndata: {\"message\": \"流式实现将在后续阶段提供\"}\n\n"

        return StreamingResponse(_event_stream(), media_type="text/event-stream")

    # 占位回答：真实 Agent 编排（决策/工具/生成）后续实现
    data = {
        "session_id": request.session_id,
        "answer": "（占位回答）当前为初步轮廓阶段，问答业务逻辑尚未实现。",
        "thinking": [],
        "tool_calls": [],
    }
    return ok(data)