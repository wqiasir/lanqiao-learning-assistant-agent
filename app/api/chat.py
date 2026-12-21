# -*- coding: utf-8 -*-
"""问答接口：调用 Agent 编排器，返回答案、决策摘要和工具记录。"""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import get_orchestrator, get_session_manager, ok
from app.models.schemas import ChatRequest

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat")
def chat(request: ChatRequest):
    session_manager = get_session_manager()
    session_manager.get_session(request.session_id)

    if request.stream:
        async def _event_stream():
            yield "event: error\ndata: {\"message\": \"当前版本请使用 stream=false，SSE 流式输出将在后续提供\"}\n\n"

        return StreamingResponse(_event_stream(), media_type="text/event-stream")

    result = get_orchestrator().handle(
        session_id=request.session_id,
        message=request.message,
        template_id=request.template_id,
    )
    return ok(result.model_dump(mode="json"))
