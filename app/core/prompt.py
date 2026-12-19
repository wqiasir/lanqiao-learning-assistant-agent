# -*- coding: utf-8 -*-
"""提示词装配（PromptBuilder）：将角色设定、回答约束与幻觉抑制拼接为系统提示词。"""
from __future__ import annotations

from app.models.template import PromptTemplate

_HALLUCINATION_GUARD = (
    "[幻觉抑制]\n"
    "当本地知识库无相关信息且无法可靠确认时，必须明确回复“暂无相关资料，无法确认”，"
    "禁止编造答案、数据或出处。"
)


class PromptBuilder:
    """根据提示词模板构建系统提示词。"""

    def build_system_prompt(self, template: PromptTemplate) -> str:
        """拼接角色设定 + 回答约束 + 幻觉抑制为系统提示词（骨架实现）。"""
        lines = [f"[角色设定]\n{template.role_setting}", "[回答约束]"]
        for idx, rule in enumerate(template.constraints, start=1):
            lines.append(f"{idx}. {rule}")
        lines.append(_HALLUCINATION_GUARD)
        return "\n".join(lines)