# -*- coding: utf-8 -*-
"""提示词模板接口（占位实现，对应 spec 5.6 拓展能力）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter

from app.api.deps import get_session_manager, ok
from app.core.exceptions import AppException, ErrorCode
from app.models.schemas import SwitchTemplateRequest

router = APIRouter(prefix="/api", tags=["template"])

_TEMPLATES_PATH = Path(__file__).resolve().parent.parent / "prompts" / "templates.json"


def _load_templates() -> List[Dict[str, Any]]:
    """读取提示词模板配置。"""
    try:
        with open(_TEMPLATES_PATH, encoding="utf-8") as f:
            return json.load(f).get("templates", [])
    except FileNotFoundError:
        return []


@router.get("/templates")
def list_templates():
    """查看可用提示词模板列表。"""
    items = [
        {
            "template_id": t["template_id"],
            "name": t["name"],
            "role_summary": str(t.get("role_setting", ""))[:30],
            "is_default": bool(t.get("is_default", False)),
        }
        for t in _load_templates()
    ]
    return ok({"items": items})


@router.put("/sessions/{session_id}/template")
def switch_template(session_id: str, body: SwitchTemplateRequest):
    """为会话切换后续回答使用的提示词模板。"""
    session_manager = get_session_manager()
    session = session_manager.get_session(session_id)
    valid_ids = {t["template_id"] for t in _load_templates()}
    if body.template_id not in valid_ids:
        raise AppException(ErrorCode.TEMPLATE_NOT_FOUND, "模板不存在")
    session.bound_template_id = body.template_id
    return ok(
        {
            "session_id": session.session_id,
            "created_at": session.created_at.isoformat(),
            "status": session.status.value,
        }
    )