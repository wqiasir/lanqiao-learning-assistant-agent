# -*- coding: utf-8 -*-
"""会话持久化（SessionStorage）骨架：落盘与恢复。

Markdown 会话文件以"首次用户输入总结"命名（对应 spec 5.3.1 与用户偏好）。
"""
from __future__ import annotations

import os
from typing import List, Optional

from app.config import get_settings
from app.models.session import Session


class SessionStorage:
    """会话文件存储（骨架实现）。"""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.base_dir = base_dir or get_settings().session_storage_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def save(self, session: Session) -> None:
        """保存会话到文件（骨架：后续实现 JSON/Markdown 落盘）。"""
        raise NotImplementedError("会话落盘逻辑将在后续阶段实现")

    def load(self, session_id: str) -> Session:
        """按标识恢复会话（骨架）。"""
        raise NotImplementedError("会话恢复逻辑将在后续阶段实现")

    def list_all(self) -> List[Session]:
        """列出磁盘上的全部会话（骨架）。"""
        raise NotImplementedError("会话列表读取逻辑将在后续阶段实现")