# -*- coding: utf-8 -*-
"""输入转义与敏感信息脱敏工具（对应 design 2.1.2 Sanitizer）。"""
from __future__ import annotations

import html
import re
from typing import Optional

# 疑似密钥/令牌：sk- 前缀串、长十六进制串、超长字母数字串
_SECRET_PATTERN = re.compile(
    r"(sk-[A-Za-z0-9_\-]{4,}|[A-Fa-f0-9]{32,}|[A-Za-z0-9_\-]{40,})"
)


def escape_html(text: Optional[str]) -> str:
    """对用于前端展示的文本做 HTML 转义，防止 XSS 注入。"""
    if text is None:
        return ""
    return html.escape(str(text), quote=True)


def mask_secret(text: Optional[str], mask: str = "***") -> str:
    """将疑似密钥/令牌替换为掩码，用于日志脱敏；空值返回空串。"""
    if not text:
        return ""
    return _SECRET_PATTERN.sub(mask, str(text))