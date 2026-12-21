# -*- coding: utf-8 -*-
"""工具注册、参数校验和统一调度。"""
from __future__ import annotations

from typing import Any, Dict, List

from pydantic import ValidationError

from app.core.exceptions import AppException, ErrorCode
from app.tools.base import BaseTool


class ToolRegistry:
    """工具注册与调度中心。"""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        if not tool.name:
            raise ValueError("工具名不能为空")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        tool = self._tools.get(name)
        if tool is None:
            raise AppException(ErrorCode.TOOL_NOT_FOUND, f"工具不存在：{name}")
        return tool

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def list_tool_instances(self) -> List[BaseTool]:
        return list(self._tools.values())

    def execute(self, name: str, arguments: Dict[str, Any]) -> Any:
        """先用 Pydantic 校验参数，再执行工具并统一转换业务异常。"""
        tool = self.get(name)
        if not isinstance(arguments, dict):
            raise AppException(ErrorCode.TOOL_INVALID_ARGS, "工具参数必须是 JSON 对象")
        try:
            validated = tool.args_model.model_validate(arguments)
            return tool.run(**validated.model_dump())
        except ValidationError as exc:
            details = "；".join(
                f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
                for error in exc.errors()
            )
            raise AppException(
                ErrorCode.TOOL_INVALID_ARGS,
                f"工具 {name} 参数错误：{details}",
            ) from exc
        except AppException:
            raise
        except Exception as exc:
            raise AppException(
                ErrorCode.INTERNAL_ERROR,
                f"工具 {name} 执行失败，请检查输入后重试",
            ) from exc
