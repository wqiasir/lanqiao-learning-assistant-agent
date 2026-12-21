# -*- coding: utf-8 -*-
"""接口公共依赖、统一响应和进程级服务单例。"""
from __future__ import annotations

from typing import Any, Optional

from app.core.agent import AgentOrchestrator
from app.memory.session_manager import SessionManager
from app.tools.calculator import CalculatorTool
from app.tools.code_explainer import CodeExplainerTool
from app.tools.doc_retriever import DocRetrieverTool
from app.tools.registry import ToolRegistry


def ok(data: Any = None) -> dict:
    return {"code": 0, "message": "ok", "data": data}


def fail(code: str, message: str) -> dict:
    return {"code": code, "message": message, "data": None}


_session_manager: Optional[SessionManager] = None
_tool_registry: Optional[ToolRegistry] = None
_orchestrator: Optional[AgentOrchestrator] = None


def get_session_manager() -> SessionManager:
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def get_tool_registry() -> ToolRegistry:
    global _tool_registry
    if _tool_registry is None:
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        registry.register(DocRetrieverTool())
        registry.register(CodeExplainerTool())
        _tool_registry = registry
    return _tool_registry


def get_orchestrator() -> AgentOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator(
            tool_registry=get_tool_registry(),
            session_manager=get_session_manager(),
        )
    return _orchestrator
