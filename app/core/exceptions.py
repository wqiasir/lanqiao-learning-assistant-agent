# -*- coding: utf-8 -*-
"""业务异常、错误码与全局异常处理骨架（对应 design 2.2 / spec 5.5）。"""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ErrorCode(str, Enum):
    """全局错误码枚举。"""

    INVALID_INPUT = "INVALID_INPUT"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    SESSION_CREATE_FAILED = "SESSION_CREATE_FAILED"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    TOOL_INVALID_ARGS = "TOOL_INVALID_ARGS"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    TOOL_NOT_FOUND = "TOOL_NOT_FOUND"
    TEMPLATE_NOT_FOUND = "TEMPLATE_NOT_FOUND"
    EXPORT_EMPTY = "EXPORT_EMPTY"
    EXPORT_FAILED = "EXPORT_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppException(Exception):
    """统一业务异常，携带错误码、面向用户的消息与 HTTP 状态码。"""

    def __init__(self, code: ErrorCode, message: str, status_code: int = 400) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def error_body(code: ErrorCode, message: str) -> Dict[str, Any]:
    """构造统一错误响应信封。"""
    return {"code": code.value, "message": message, "data": None}


def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理：业务异常与未预期异常均映射为统一信封（脱敏细化后续补齐）。"""

    @app.exception_handler(AppException)
    async def _handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        # 骨架阶段：仅返回友好提示，不暴露堆栈；详细日志记录后续接入
        return JSONResponse(
            status_code=500,
            content=error_body(ErrorCode.INTERNAL_ERROR, "系统繁忙，请稍后重试"),
        )