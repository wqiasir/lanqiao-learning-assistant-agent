# -*- coding: utf-8 -*-
"""服务端模型配置查询：返回当前生效配置，密钥仅以掩码返回。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ok
from app.config import get_settings

router = APIRouter(prefix="/api", tags=["config"])
_API_KEY_MASK = "********"


@router.get("/config")
def get_config():
    """返回服务端 .env 当前生效的模型配置；绝不返回明文密钥。"""
    settings = get_settings()
    has_key = bool(settings.llm_api_key and settings.llm_api_key != "your-api-key-here")
    return ok(
        {
            "base_url": settings.llm_base_url,
            "model": settings.llm_model,
            "api_key_set": has_key,
            "api_key_masked": _API_KEY_MASK if has_key else "",
        }
    )