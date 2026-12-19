# -*- coding: utf-8 -*-
"""计算器工具（占位/桩实现）。真实安全求值逻辑后续实现。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.tools.base import BaseTool


class CalculatorArgs(BaseModel):
    """计算器工具入参。"""

    expression: str


class CalculatorTool(BaseTool):
    """对数学表达式求值的工具（桩）。"""

    name = "calculator"
    description = "计算数学表达式（四则运算、括号、幂运算等）并返回结果。"
    args_model = CalculatorArgs

    def run(self, **kwargs: Any) -> Any:
        # 后续实现须使用安全解析，禁止 eval/exec 任意代码
        raise NotImplementedError("计算器工具的业务逻辑将在后续阶段实现（禁止 eval 任意代码）")