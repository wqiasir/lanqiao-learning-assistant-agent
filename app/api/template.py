# -*- coding: utf-8 -*-
"""提示词模板管理：列表、新增、修改、删除和会话切换。"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter

from app.api.deps import get_session_manager, ok
from app.core.exceptions import AppException, ErrorCode
from app.models.schemas import SwitchTemplateRequest
from app.models.template import PromptTemplate

router = APIRouter(prefix="/api", tags=["template"])
_TEMPLATES_PATH = Path(__file__).resolve().parent.parent / "prompts" / "templates.json"
_lock = threading.RLock()


def _load_templates() -> List[Dict[str, Any]]:
    try:
        raw = json.loads(_TEMPLATES_PATH.read_text(encoding="utf-8-sig")).get("templates", [])
        return [PromptTemplate.model_validate(item).model_dump() for item in raw]
    except FileNotFoundError:
        return []
    except (json.JSONDecodeError, ValueError) as exc:
        raise AppException(ErrorCode.INTERNAL_ERROR, "提示词模板配置格式不正确") from exc


def _save_templates(templates: List[Dict[str, Any]]) -> None:
    temporary = _TEMPLATES_PATH.with_suffix(".json.tmp")
    try:
        temporary.write_text(
            json.dumps({"templates": templates}, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(_TEMPLATES_PATH)
    except OSError as exc:
        raise AppException(ErrorCode.INTERNAL_ERROR, "提示词模板保存失败") from exc


@router.get("/templates")
def list_templates():
    items = [
        {
            "template_id": t["template_id"],
            "name": t["name"],
            "role_summary": str(t.get("role_setting", ""))[:30],
            "role_setting": str(t.get("role_setting", "")),
            "constraints": list(t.get("constraints", [])),
            "is_default": bool(t.get("is_default", False)),
        }
        for t in _load_templates()
    ]
    return ok({"items": items})


@router.post("/templates")
def create_template(template: PromptTemplate):
    with _lock:
        templates = _load_templates()
        if any(item["template_id"] == template.template_id for item in templates):
            raise AppException(ErrorCode.INVALID_INPUT, "模板 ID 已存在")
        if template.is_default:
            for item in templates:
                item["is_default"] = False
        templates.append(template.model_dump())
        _save_templates(templates)
    return ok(template.model_dump())


@router.put("/templates/{template_id}")
def update_template(template_id: str, template: PromptTemplate):
    with _lock:
        templates = _load_templates()
        index = next((i for i, item in enumerate(templates) if item["template_id"] == template_id), None)
        if index is None:
            raise AppException(ErrorCode.TEMPLATE_NOT_FOUND, "模板不存在")
        if template.template_id != template_id:
            raise AppException(ErrorCode.INVALID_INPUT, "路径中的模板 ID 与请求体不一致")
        if template.is_default:
            for item in templates:
                item["is_default"] = False
        templates[index] = template.model_dump()
        _save_templates(templates)
    return ok(template.model_dump())


@router.delete("/templates/{template_id}")
def delete_template(template_id: str):
    with _lock:
        templates = _load_templates()
        target = next((item for item in templates if item["template_id"] == template_id), None)
        if target is None:
            raise AppException(ErrorCode.TEMPLATE_NOT_FOUND, "模板不存在")
        if target["is_default"]:
            raise AppException(ErrorCode.INVALID_INPUT, "默认模板不能删除")
        _save_templates([item for item in templates if item["template_id"] != template_id])
        # 已绑定被删模板的会话回退到默认模板，避免后续问答失效。
        manager = get_session_manager()
        for session in manager.list_sessions():
            if session.bound_template_id == template_id:
                manager.update_template(session.session_id, "default")
    return ok({"template_id": template_id, "deleted": True})


@router.put("/sessions/{session_id}/template")
def switch_template(session_id: str, body: SwitchTemplateRequest):
    valid_ids = {t["template_id"] for t in _load_templates()}
    if body.template_id not in valid_ids:
        raise AppException(ErrorCode.TEMPLATE_NOT_FOUND, "模板不存在")
    session = get_session_manager().update_template(session_id, body.template_id)
    return ok(
        {
            "session_id": session.session_id,
            "created_at": session.created_at.isoformat(),
            "status": session.status.value,
        }
    )
