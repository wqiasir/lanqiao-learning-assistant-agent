# -*- coding: utf-8 -*-
"""大模型客户端封装（占位/桩实现）。真实调用、重试与超时后续实现。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.config import get_settings


class LLMClient:
    """封装大模型 API 调用，统一读取重试与超时配置。"""

    def __init__(self) -> None:
        self._settings = get_settings()

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """发送对话请求（骨架占位，不发起真实网络调用）。

        预留返回结构：``{"content": str, "tool_calls": list}``。
        """
        raise NotImplementedError("LLMClient.chat 的真实模型调用将在后续阶段实现")