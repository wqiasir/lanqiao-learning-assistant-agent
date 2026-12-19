# -*- coding: utf-8 -*-
"""知识库文档领域模型（对应 spec 6.5）。"""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.enums import DocFormat


class KnowledgeDoc(BaseModel):
    """供检索工具消费的本地知识库文档。"""

    doc_id: str = Field(..., description="文档唯一标识")
    file_name: str = Field(..., description="文件名")
    format: DocFormat = Field(..., description="文档格式：markdown / txt")
    content: str = Field(..., description="文档内容，作为检索与回答依据的来源文本")