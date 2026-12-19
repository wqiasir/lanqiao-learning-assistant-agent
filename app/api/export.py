# -*- coding: utf-8 -*-
"""会话导出接口（占位实现，对应 spec 5.6 会话导出）。"""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import get_session_manager
from app.core.exceptions import AppException, ErrorCode

router = APIRouter(prefix="/api", tags=["export"])


@router.post("/sessions/{session_id}/export")
def export_session(session_id: str):
    """将会话导出为 Markdown 文件，文件名以首次用户输入总结命名。"""
    session_manager = get_session_manager()
    session = session_manager.get_session(session_id)
    messages = session_manager.list_messages(session_id)
    if not messages:
        raise AppException(ErrorCode.EXPORT_EMPTY, "会话为空，无法导出")

    title = session.first_user_summary or "会话导出"
    content = f"# {title}\n\n（占位导出内容，完整导出逻辑将在后续阶段实现）\n"
    filename = quote(f"{title}.md")
    return Response(
        content=content,
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )