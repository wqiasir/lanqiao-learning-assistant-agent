# -*- coding: utf-8 -*-
"""基于 Python AST 白名单的安全计算器，不执行任意用户代码。"""
from __future__ import annotations

import ast
import math
import operator
from typing import Any, Callable, Dict

from pydantic import BaseModel, Field

from app.core.exceptions import AppException, ErrorCode
from app.tools.base import BaseTool


class CalculatorArgs(BaseModel):
    """计算器工具入参。"""

    expression: str = Field(min_length=1, max_length=300, description="待计算的数学表达式")


class CalculatorTool(BaseTool):
    """仅允许数值、白名单运算符与数学函数，绝不使用 eval/exec。"""

    name = "calculator"
    description = "计算数学表达式，支持四则运算、括号、幂、常见数学函数及 pi/e 常量。"
    args_model = CalculatorArgs

    _binary_ops: Dict[type, Callable[[float, float], float]] = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    _unary_ops = {ast.UAdd: operator.pos, ast.USub: operator.neg}
    _functions = {
        "abs": abs,
        "round": round,
        "sqrt": math.sqrt,
        "pow": pow,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "log": math.log,
        "log10": math.log10,
        "exp": math.exp,
        "floor": math.floor,
        "ceil": math.ceil,
    }
    _constants = {"pi": math.pi, "e": math.e}

    @classmethod
    def _evaluate(cls, node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return cls._evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            if isinstance(node.value, int) and abs(node.value) > 10**100:
                raise ValueError("整数过大")
            return node.value
        if isinstance(node, ast.Name) and node.id in cls._constants:
            return cls._constants[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in cls._binary_ops:
            left, right = cls._evaluate(node.left), cls._evaluate(node.right)
            if isinstance(node.op, ast.Pow):
                if abs(right) > 1000 or (isinstance(right, int) and abs(left) > 10 and abs(right) > 100):
                    raise ValueError("幂运算超出允许范围")
            result = cls._binary_ops[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp) and type(node.op) in cls._unary_ops:
            result = cls._unary_ops[type(node.op)](cls._evaluate(node.operand))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = cls._functions.get(node.func.id)
            if function is None or node.keywords:
                raise ValueError("仅支持白名单数学函数和位置参数")
            args = [cls._evaluate(arg) for arg in node.args]
            if function is round and len(args) == 2 and (not isinstance(args[1], int) or abs(args[1]) > 100):
                raise ValueError("round 的小数位数超出允许范围")
            if len(args) > 3:
                raise ValueError("函数参数过多")
            result = function(*args)
        else:
            raise ValueError("表达式包含不支持的语法")
        if isinstance(result, complex):
            raise ValueError("不支持复数结果")
        if isinstance(result, float) and not math.isfinite(result):
            raise ValueError("计算结果不是有限数值")
        if isinstance(result, int) and abs(result) > 10**100:
            raise ValueError("计算结果过大")
        return result

    def run(self, **kwargs: Any) -> Any:
        expression = str(kwargs["expression"]).strip().replace("×", "*").replace("÷", "/").replace("^", "**")
        try:
            tree = ast.parse(expression, mode="eval")
            result = self._evaluate(tree)
            return {"expression": expression, "result": result}
        except (SyntaxError, ValueError, TypeError, ArithmeticError, OverflowError) as exc:
            raise AppException(
                ErrorCode.TOOL_INVALID_ARGS,
                f"计算器无法处理该表达式：{exc}",
            ) from exc
