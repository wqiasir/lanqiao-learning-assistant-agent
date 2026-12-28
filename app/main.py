# -*- coding: utf-8 -*-
"""FastAPI 应用入口：注册路由、健康检查、静态资源与全局异常处理。"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import chat, config, export, files, session, template
from app.api.deps import ok
from app.core.exceptions import register_exception_handlers
from app.core.llm_client import LLMClient

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="学习助手 Agent 系统", version="0.1.0")
register_exception_handlers(app)
app.include_router(chat.router)
app.include_router(config.router)
app.include_router(files.router)
app.include_router(session.router)
app.include_router(template.router)
app.include_router(export.router)


@app.get("/api/health")
def health():
    """健康检查：模型状态表示配置是否完整，不额外发起收费请求。"""
    return ok({"status": "ok", "llm_available": LLMClient().is_available()})


if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

