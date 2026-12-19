# -*- coding: utf-8 -*-
"""本地文档检索工具（占位/桩实现）。真实检索逻辑后续实现。"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel

from app.tools.base import BaseTool


class DocRetrieverArgs(BaseModel):
    """文档检索工具入参。"""

    query: str
    top_k: Optional[int] = None


class DocRetrieverTool(BaseTool):
    """在本地知识库中检索相关片段的工具（桩）。"""

    name = "doc_retriever"
    description = "在本地知识库文档中检索与问题最相关的文本片段。"
    args_model = DocRetrieverArgs

    def run(self, **kwargs: Any) -> Any:
        raise NotImplementedError("文档检索工具的业务逻辑将在后续阶段实现")