# -*- coding: utf-8 -*-
"""代码静态解释工具：Python AST 结构分析，绝不执行用户代码。"""
from __future__ import annotations

import ast
from typing import Any, List, Optional

from pydantic import BaseModel, Field

from app.core.exceptions import AppException, ErrorCode
from app.tools.base import BaseTool


class CodeExplainerArgs(BaseModel):
    code: str = Field(min_length=1, max_length=20000, description="待解释的源代码")
    language: Optional[str] = Field(default="python", max_length=30, description="编程语言")


class CodeExplainerTool(BaseTool):
    name = "code_explainer"
    description = "静态解释代码结构，Python 使用 AST 提取函数、类、导入和调用关系；不会执行代码。"
    args_model = CodeExplainerArgs

    @staticmethod
    def _call_name(node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            parent = CodeExplainerTool._call_name(node.value)
            return f"{parent}.{node.attr}" if parent else node.attr
        return "动态调用"

    @classmethod
    def _function_info(cls, node: Any) -> dict:
        arguments = [arg.arg for arg in node.args.args]
        calls = []
        attributes = []
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                name = cls._call_name(child.func)
                if name not in calls:
                    calls.append(name)
            elif isinstance(child, ast.Attribute):
                name = cls._call_name(child)
                if name and name not in attributes:
                    attributes.append(name)
        return {
            "name": node.name,
            "line": node.lineno,
            "arguments": arguments,
            "docstring": ast.get_docstring(node) or "",
            "calls": calls,
            "attributes": attributes,
            "async": isinstance(node, ast.AsyncFunctionDef),
        }
    def run(self, **kwargs: Any) -> Any:
        code = kwargs["code"]
        language = (kwargs.get("language") or "python").lower()
        if language not in ("python", "py"):
            return {
                "language": language,
                "executed": False,
                "summary": f"这是 {language} 代码，共 {len(code.splitlines())} 行；当前仅提供文本统计，详细结构解析支持 Python。",
            }
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            raise AppException(
                ErrorCode.TOOL_INVALID_ARGS,
                f"Python 代码语法错误：第 {exc.lineno or '?'} 行，{exc.msg}",
            ) from exc

        imports: List[str] = []
        functions = []
        classes = []
        variables: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append(node.module or "相对导入")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(self._function_info(node))
            elif isinstance(node, ast.ClassDef):
                classes.append(
                    {
                        "name": node.name,
                        "line": node.lineno,
                        "methods": [child.name for child in node.body if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))],
                        "docstring": ast.get_docstring(node) or "",
                    }
                )
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name) and target.id not in variables:
                        variables.append(target.id)

        parts = [f"这段 Python 代码共 {len(code.splitlines())} 行，静态分析未执行任何代码。"]
        if imports:
            parts.append("依赖/导入：" + "、".join(dict.fromkeys(imports)) + "。")
        if variables:
            parts.append("主要变量：" + "、".join(variables[:20]) + "。")
        for function in functions:
            description = f"函数 {function['name']}({', '.join(function['arguments'])}) 定义于第 {function['line']} 行"
            if function["docstring"]:
                description += f"，文档说明：{function['docstring']}"
            if function["calls"]:
                description += "，主要调用：" + "、".join(function["calls"])
            if function["attributes"]:
                description += "，使用属性：" + "、".join(function["attributes"])
            parts.append(description + "。")
        for item in classes:
            parts.append(
                f"类 {item['name']} 定义于第 {item['line']} 行，包含方法：{', '.join(item['methods']) or '无'}。"
            )
        if not imports and not functions and not classes and not variables:
            parts.append("代码由表达式或控制流组成，没有定义函数、类、导入或变量。")
        return {
            "language": "python",
            "executed": False,
            "summary": "\n".join(parts),
            "imports": list(dict.fromkeys(imports)),
            "functions": functions,
            "classes": classes,
        }
