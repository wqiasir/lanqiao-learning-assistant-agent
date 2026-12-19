# -*- coding: utf-8 -*-
"""接口层公共依赖与统一响应信封构造（对应 design 2.2 统一信封 {code,message,data}）。"""
from __future__ import annotations

from typing import Any, Optional

from app.memory.session_manager import SessionManager
from app.tools.calculator import CalculatorTool
from app.tools.code_explainer import CodeExplainerTool
from app.tools.doc_retriever import DocRetrieverTool
from app.tools.registry import ToolRegistry


def ok(data: Any = None) -> dict:
    """成功响应信封。"""
    return {"code": 0, "message": "ok", "data": data}


def fail(code: str, message: str) -> dict:
    """失败响应信封。"""
    return {"code": code, "message": message, "data": None}


# ===== 进程级内存单例（骨架阶段） =====
_session_manager: Optional[SessionManager] = None
_tool_registry: Optional[ToolRegistry] = None


def get_session_manager() -> SessionManager:
    """获取会话管理器单例。"""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def get_tool_registry() -> ToolRegistry:
    """获取工具注册表单例，并注册内置工具。"""
    global _tool_registry
    if _tool_registry is None:
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        registry.register(DocRetrieverTool())
        registry.register(CodeExplainerTool())
        _tool_registry = registry
    return _tool_registry