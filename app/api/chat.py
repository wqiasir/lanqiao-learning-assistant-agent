# -*- coding: utf-8 -*-
"""聊天与模型调用。"""
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import get_orchestrator, get_session_manager, get_tool_registry, ok
from app.config import get_settings
from app.core.agent import AgentOrchestrator
from app.core.llm_client import LLMClient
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

    orchestrator = get_orchestrator()
    if request.api_config:
        overrides = {key: value for key, value in {
            "llm_api_key": request.api_config.api_key,
            "llm_base_url": request.api_config.base_url,
            "llm_model": request.api_config.model,
        }.items() if value}
        if overrides:
            settings = get_settings().model_copy(update=overrides)
            orchestrator = AgentOrchestrator(
                llm_client=LLMClient(settings),
                tool_registry=get_tool_registry(),
                session_manager=session_manager,
            )
    result = orchestrator.handle(
        session_id=request.session_id,
        message=request.message,
        template_id=request.template_id,
        document_context=request.document_context.model_dump() if request.document_context else None,
    )
    return ok(result.model_dump(mode="json"))
