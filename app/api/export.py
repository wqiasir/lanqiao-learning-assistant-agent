# -*- coding: utf-8 -*-
"""会话导出接口：输出包含对话和工具记录的完整 Markdown。"""
from __future__ import annotations

import json
import re
from urllib.parse import quote

from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import get_session_manager
from app.core.exceptions import AppException, ErrorCode

router = APIRouter(prefix="/api", tags=["export"])


@router.post("/sessions/{session_id}/export")
def export_session(session_id: str, format: Literal["markdown", "txt", "json"] = "markdown"):
    session_manager = get_session_manager()
    session = session_manager.get_session(session_id)
    messages = session_manager.list_messages(session_id)
    if not messages:
        raise AppException(ErrorCode.EXPORT_EMPTY, "会话为空，无法导出")

    title = (session.custom_title or session.first_user_summary or "会话导出").replace("\n", " ")
    lines = [
        f"# {title}",
        "",
        f"- 会话 ID：`{session.session_id}`",
        f"- 创建时间：{session.created_at.isoformat()}",
        f"- 提示词模板：`{session.bound_template_id}`",
        "",
        "---",
        "",
    ]
    for message in messages:
        timestamp = message.timestamp.isoformat()
        if message.role.value == "user":
            lines.extend([f"## 我 · {timestamp}", "", message.content, ""])
        elif message.role.value == "assistant":
            lines.extend([f"## 学习助手 · {timestamp}", "", message.content, ""])
        elif message.role.value == "tool" and message.tool_call:
            call = message.tool_call
            lines.extend(
                [
                    f"### 工具调用：{call.tool_name}",
                    "",
                    f"- 状态：`{call.status.value}`",
                    f"- 耗时：{call.duration_ms} ms",
                    "- 参数：",
                    "",
                    "```json",
                    json.dumps(call.arguments, ensure_ascii=False, indent=2),
                    "```",
                    "",
                    "- 结果：",
                    "",
                    "```text",
                    call.result or "",
                    "```",
                    "",
                ]
            )
    safe_title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title)[:80] or "session"
    if format == "json":
        content = json.dumps({
            "session": session.model_dump(mode="json"),
            "messages": [message.model_dump(mode="json") for message in messages],
        }, ensure_ascii=False, indent=2)
        media_type = "application/json; charset=utf-8"
    elif format == "txt":
        content = title + "\n" + "=" * 30 + "\n\n" + "\n\n".join(
            ("我" if m.role.value == "user" else "学习助手" if m.role.value == "assistant" else "工具调用")
            + " · " + m.timestamp.isoformat() + "\n" + m.content for m in messages
        )
        media_type = "text/plain; charset=utf-8"
    else:
        content = "\n".join(lines)
        media_type = "text/markdown; charset=utf-8"
    return Response(
        content=content.encode("utf-8"),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename=\"session.{format if format != 'markdown' else 'md'}\"; filename*=UTF-8''{quote(safe_title)}.{format if format != 'markdown' else 'md'}"},
    )
