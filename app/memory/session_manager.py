# -*- coding: utf-8 -*-
"""会话管理（SessionManager）骨架：多轮上下文维护与会话生命周期。真实持久化后续实现。"""
from __future__ import annotations

import uuid
from typing import Dict, List

from app.core.exceptions import AppException, ErrorCode
from app.models.enums import MessageRole, SessionStatus
from app.models.message import Message
from app.models.session import Session


class SessionManager:
    """会话管理：新建、查询、清空、追加消息、列表（骨架实现，内存为主）。"""

    def __init__(self) -> None:
        self._sessions: Dict[str, Session] = {}
        self._messages: Dict[str, List[Message]] = {}

    def create_session(self) -> Session:
        """创建空上下文会话并返回（生成唯一标识与对象）。"""
        session = Session(session_id=f"s-{uuid.uuid4().hex[:12]}")
        self._sessions[session.session_id] = session
        self._messages[session.session_id] = []
        return session

    def get_session(self, session_id: str) -> Session:
        """获取会话；不存在时抛 SESSION_NOT_FOUND。"""
        session = self._sessions.get(session_id)
        if session is None:
            raise AppException(ErrorCode.SESSION_NOT_FOUND, "会话不存在，请新建会话")
        return session

    def clear_history(self, session_id: str) -> None:
        """清空会话历史：清空消息列表并将状态置为 CLEARED。"""
        self.get_session(session_id)
        self._messages[session_id] = []
        self._sessions[session_id].status = SessionStatus.CLEARED

    def append_message(self, session_id: str, message: Message) -> None:
        """追加一条消息到会话；首条用户消息用于生成首问摘要（供文件命名）。"""
        session = self.get_session(session_id)
        self._messages[session_id].append(message)
        if not session.first_user_summary and message.role == MessageRole.USER:
            session.first_user_summary = message.content.strip()[:20]

    def list_messages(self, session_id: str) -> List[Message]:
        """获取会话消息列表（副本）。"""
        self.get_session(session_id)
        return list(self._messages.get(session_id, []))

    def list_sessions(self) -> List[Session]:
        """列出所有会话。"""
        return list(self._sessions.values())