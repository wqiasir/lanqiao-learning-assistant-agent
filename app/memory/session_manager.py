# -*- coding: utf-8 -*-
"""会话管理：多轮上下文、生命周期和自动持久化。"""
from __future__ import annotations

import threading
import uuid
from typing import Dict, List, Optional

from app.core.exceptions import AppException, ErrorCode
from app.memory.storage import SessionStorage
from app.models.enums import MessageRole, SessionStatus
from app.models.message import Message
from app.models.session import Session


class SessionManager:
    """维护会话内存索引，并在每次变更后写入 SessionStorage。"""

    def __init__(self, storage: Optional[SessionStorage] = None, persist: bool = True) -> None:
        self.storage = storage if storage is not None else (SessionStorage() if persist else None)
        self._sessions: Dict[str, Session] = {}
        self._messages: Dict[str, List[Message]] = {}
        self._lock = threading.RLock()
        if self.storage:
            for session in self.storage.list_all():
                try:
                    self._sessions[session.session_id] = session
                    self._messages[session.session_id] = self.storage.load_messages(session.session_id)
                except AppException:
                    continue

    def _persist(self, session_id: str) -> None:
        if self.storage:
            self.storage.save(self._sessions[session_id], self._messages[session_id])

    def create_session(self) -> Session:
        with self._lock:
            session = Session(session_id=f"s-{uuid.uuid4().hex[:12]}")
            self._sessions[session.session_id] = session
            self._messages[session.session_id] = []
            self._persist(session.session_id)
            return session

    def get_session(self, session_id: str) -> Session:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise AppException(ErrorCode.SESSION_NOT_FOUND, "会话不存在，请新建会话")
            return session

    def clear_history(self, session_id: str) -> None:
        with self._lock:
            session = self.get_session(session_id)
            self._messages[session_id] = []
            session.status = SessionStatus.CLEARED
            self._persist(session_id)

    def append_message(self, session_id: str, message: Message) -> None:
        with self._lock:
            session = self.get_session(session_id)
            self._messages[session_id].append(message)
            if message.role == MessageRole.USER and session.status == SessionStatus.CLEARED:
                session.status = SessionStatus.ACTIVE
            if not session.first_user_summary and message.role == MessageRole.USER:
                session.first_user_summary = message.content.strip()[:20]
            self._persist(session_id)

    def update_template(self, session_id: str, template_id: str) -> Session:
        with self._lock:
            session = self.get_session(session_id)
            session.bound_template_id = template_id
            self._persist(session_id)
            return session

    def list_messages(self, session_id: str) -> List[Message]:
        with self._lock:
            self.get_session(session_id)
            return list(self._messages.get(session_id, []))

    def rename_session(self, session_id: str, title: str) -> Session:
        title = title.strip()
        if not title:
            raise AppException(ErrorCode.INVALID_INPUT, "会话名称不能为空")
        with self._lock:
            session = self.get_session(session_id)
            session.custom_title = title[:80]
            self._persist(session_id)
            return session

    def set_pinned(self, session_id: str, pinned: bool) -> Session:
        with self._lock:
            session = self.get_session(session_id)
            session.pinned = pinned
            self._persist(session_id)
            return session

    def delete_session(self, session_id: str) -> None:
        """删除会话及其消息；已不存在的会话按删除成功处理。"""
        with self._lock:
            self.get_session(session_id)
            if self.storage:
                self.storage.delete(session_id)
            self._sessions.pop(session_id, None)
            self._messages.pop(session_id, None)

    def list_sessions(self) -> List[Session]:
        with self._lock:
            return sorted(self._sessions.values(), key=lambda item: (item.pinned, item.created_at), reverse=True)
