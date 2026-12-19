# -*- coding: utf-8 -*-
"""代码解释工具（拓展，占位/桩实现）。

注意：仅做静态语义解释，严禁真实执行用户代码（对应 spec 4.3.3 / 1.4.4）。
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel

from app.tools.base import BaseTool


class CodeExplainerArgs(BaseModel):
    """代码解释工具入参。"""

    code: str
    language: Optional[str] = None


class CodeExplainerTool(BaseTool):
    """对代码片段做静态语义解释的工具（桩），不执行代码。"""

    name = "code_explainer"
    description = "对用户提交的代码片段进行静态语义解释说明，不执行代码。"
    args_model = CodeExplainerArgs

    def run(self, **kwargs: Any) -> Any:
        raise NotImplementedError("代码解释工具的业务逻辑将在后续阶段实现（仅静态解释，禁止执行）")