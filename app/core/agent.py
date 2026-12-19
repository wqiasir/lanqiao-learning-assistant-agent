# -*- coding: utf-8 -*-
"""Agent 编排（AgentOrchestrator）骨架。

真实"理解 → 决策 → 工具 → 生成"编排逻辑将在后续阶段实现，本阶段仅提供类结构与依赖装配。
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from app.core.llm_client import LLMClient
from app.core.prompt import PromptBuilder
from app.models.schemas import ChatResponse
from app.tools.registry import ToolRegistry

if TYPE_CHECKING:  # 仅用于类型检查，避免运行时对记忆层的硬依赖
    from app.memory.session_manager import SessionManager


class AgentOrchestrator:
    """驱动问答主流程的编排器（桩）。"""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        tool_registry: Optional[ToolRegistry] = None,
        session_manager: Optional["SessionManager"] = None,
    ) -> None:
        self.llm_client = llm_client or LLMClient()
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.tool_registry = tool_registry or ToolRegistry()
        self.session_manager = session_manager

    def handle(
        self,
        session_id: str,
        message: str,
        template_id: Optional[str] = None,
    ) -> ChatResponse:
        """处理一次问答；骨架阶段抛出 NotImplementedError，真实编排后续实现。"""
        raise NotImplementedError("AgentOrchestrator.handle 的真实编排逻辑将在后续阶段实现")