# -*- coding: utf-8 -*-
"""工具注册表：注册、查找与统一调度（对应 design 2.1.2 ToolRegistry）。"""
from __future__ import annotations

from typing import Any, Dict, List

from app.core.exceptions import AppException, ErrorCode
from app.tools.base import BaseTool


class ToolRegistry:
    """工具注册与调度中心。"""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """注册一个工具实例。"""
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        """按名获取工具；不存在时抛 TOOL_NOT_FOUND。"""
        tool = self._tools.get(name)
        if tool is None:
            raise AppException(ErrorCode.TOOL_NOT_FOUND, f"工具不存在：{name}")
        return tool

    def list_tools(self) -> List[str]:
        """列出已注册工具名。"""
        return list(self._tools.keys())

    def execute(self, name: str, arguments: Dict[str, Any]) -> Any:
        """统一拦截调用入口（真实计时、记录与参数校验为骨架预留，后续补齐）。"""
        tool = self.get(name)
        return tool.run(**arguments)