# -*- coding: utf-8 -*-
"""会话管理接口：新建、恢复列表、详情与清空历史。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import get_session_manager, ok
from app.models.enums import SessionStatus

router = APIRouter(prefix="/api", tags=["session"])


@router.post("/sessions")
def create_session():
    session = get_session_manager().create_session()
    return ok(
        {
            "session_id": session.session_id,
            "created_at": session.created_at.isoformat(),
            "status": session.status.value,
        }
    )


@router.get("/sessions")
def list_sessions():
    sessions = get_session_manager().list_sessions()
    items = [
        {
            "session_id": s.session_id,
            "title": s.first_user_summary or "(新会话)",
            "created_at": s.created_at.isoformat(),
            "status": s.status.value,
        }
        for s in sessions
    ]
    return ok({"items": items})


@router.get("/sessions/{session_id}")
def get_session_detail(session_id: str):
    session_manager = get_session_manager()
    session = session_manager.get_session(session_id)
    messages = [
        {
            "role": m.role.value,
            "content": m.content,
            "timestamp": m.timestamp.isoformat(),
            "tool_call": m.tool_call.model_dump(mode="json") if m.tool_call else None,
        }
        for m in session_manager.list_messages(session_id)
    ]
    return ok(
        {
            "session_id": session.session_id,
            "status": session.status.value,
            "bound_template_id": session.bound_template_id,
            "messages": messages,
        }
    )


@router.delete("/sessions/{session_id}/messages")
def clear_history(session_id: str):
    get_session_manager().clear_history(session_id)
    return ok({"session_id": session_id, "status": SessionStatus.CLEARED.value})
