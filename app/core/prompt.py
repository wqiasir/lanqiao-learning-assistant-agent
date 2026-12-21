# -*- coding: utf-8 -*-
"""提示词模板装配：角色、约束、工具使用与幻觉抑制。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from app.core.exceptions import AppException, ErrorCode
from app.models.template import PromptTemplate

_TEMPLATES_PATH = Path(__file__).resolve().parent.parent / "prompts" / "templates.json"

_HALLUCINATION_GUARD = (
    "[幻觉抑制]\n"
    "当本地知识库无相关信息且无法可靠确认时，必须明确回复“暂无相关资料，无法确认”，"
    "禁止编造答案、数据或出处。"
)

_TOOL_POLICY = (
    "[工具使用]\n"
    "1. 数值计算必须调用 calculator，不要自行心算。\n"
    "2. 涉及本地课程资料、文档事实的问题必须先调用 doc_retriever；只能依据返回片段回答并注明来源文件。\n"
    "3. doc_retriever 返回 found=false 或空结果时，不得编造资料内容，应回复“暂无相关资料，无法确认”。\n"
    "4. 工具调用失败时如实说明，不得假装工具已经成功执行。"
)


class PromptBuilder:
    """根据提示词模板构建系统提示词。"""

    def load_template(self, template_id: Optional[str] = None) -> PromptTemplate:
        try:
            templates = json.loads(_TEMPLATES_PATH.read_text(encoding="utf-8")).get("templates", [])
        except (OSError, json.JSONDecodeError) as exc:
            raise AppException(ErrorCode.TEMPLATE_NOT_FOUND, "提示词模板配置不可用") from exc
        selected = None
        if template_id:
            selected = next((item for item in templates if item.get("template_id") == template_id), None)
        else:
            selected = next((item for item in templates if item.get("is_default")), None)
            selected = selected or (templates[0] if templates else None)
        if selected is None:
            raise AppException(ErrorCode.TEMPLATE_NOT_FOUND, f"提示词模板不存在：{template_id}")
        return PromptTemplate.model_validate(selected)

    def build_system_prompt(self, template: PromptTemplate) -> str:
        lines = [f"[角色设定]\n{template.role_setting}", "[回答约束]"]
        for idx, rule in enumerate(template.constraints, start=1):
            lines.append(f"{idx}. {rule}")
        lines.extend([_HALLUCINATION_GUARD, _TOOL_POLICY])
        return "\n".join(lines)
