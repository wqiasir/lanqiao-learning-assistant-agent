# -*- coding: utf-8 -*-
"""聊天与模型调用。"""
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import get_orchestrator, get_session_manager, get_tool_registry, ok
from app.config import get_settings
from app.core.agent import AgentOrchestrator
from app.core.exceptions import AppException
from app.core.llm_client import LLMClient
from app.models.schemas import ChatRequest

router = APIRouter(prefix="/api", tags=["chat"])


def _build_orchestrator(request: ChatRequest) -> AgentOrchestrator:
    """按请求构造编排器；浏览器端临时 API 配置会覆盖服务器默认设置。"""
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
                session_manager=get_session_manager(),
            )
    return orchestrator


def _sse(event: dict) -> str:
    """将事件序列化为 SSE 文本块。"""
    return "event: " + event["event"] + "\ndata: " + json.dumps(event["data"], ensure_ascii=False) + "\n\n"


@router.post("/chat")
def chat(request: ChatRequest):
    session_manager = get_session_manager()
    session_manager.get_session(request.session_id)
    document_context = request.document_context.model_dump() if request.document_context else None

    if request.stream:
        orchestrator = _build_orchestrator(request)

        async def _event_stream():
            try:
                for event in orchestrator.stream(
                    session_id=request.session_id,
                    message=request.message,
                    template_id=request.template_id,
                    document_context=document_context,
                ):
                    yield _sse(event)
            except AppException as exc:
                yield _sse({"event": "error", "data": {"code": exc.code.value, "message": exc.message}})
            except Exception:
                yield _sse({"event": "error", "data": {"code": "INTERNAL_ERROR", "message": "系统繁忙，请稍后重试"}})

        return StreamingResponse(_event_stream(), media_type="text/event-stream")

    orchestrator = _build_orchestrator(request)
    result = orchestrator.handle(
        session_id=request.session_id,
        message=request.message,
        template_id=request.template_id,
        document_context=document_context,
    )
    return ok(result.model_dump(mode="json"))
