# -*- coding: utf-8 -*-
"""会话 JSON 持久化：原子落盘、按首问摘要命名、重启恢复。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable, List, Optional

from app.config import get_settings
from app.core.exceptions import AppException, ErrorCode
from app.models.message import Message
from app.models.session import Session


class SessionStorage:
    """将会话及消息保存到本地 JSON 文件。"""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.base_dir = Path(base_dir or get_settings().session_storage_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _check_session_id(session_id: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", session_id):
            raise AppException(ErrorCode.SESSION_NOT_FOUND, "会话不存在，请新建会话")

    @staticmethod
    def _safe_title(title: str) -> str:
        title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip().strip(".")
        title = re.sub(r"\s+", "_", title)
        return title[:40] or "新会话"

    def _find_path(self, session_id: str) -> Optional[Path]:
        self._check_session_id(session_id)
        matches = sorted(self.base_dir.glob(f"*_{session_id}.json"))
        return matches[0] if matches else None

    def _target_path(self, session: Session) -> Path:
        self._check_session_id(session.session_id)
        return self.base_dir / f"{self._safe_title(session.custom_title or session.first_user_summary)}_{session.session_id}.json"

    @staticmethod
    def _read(path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AppException(ErrorCode.INTERNAL_ERROR, "会话文件读取失败") from exc

    def save(self, session: Session, messages: Iterable[Message]) -> None:
        """先写临时文件再替换，避免中断留下半个 JSON。"""
        path = self._target_path(session)
        previous = self._find_path(session.session_id)
        payload = {
            "session": session.model_dump(mode="json"),
            "messages": [message.model_dump(mode="json") for message in messages],
        }
        temporary = path.with_suffix(".json.tmp")
        try:
            temporary.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            temporary.replace(path)
            if previous and previous != path:
                previous.unlink()
        except OSError as exc:
            raise AppException(ErrorCode.SESSION_CREATE_FAILED, "会话保存失败，请检查存储目录权限") from exc

    def load(self, session_id: str) -> Session:
        path = self._find_path(session_id)
        if path is None:
            raise AppException(ErrorCode.SESSION_NOT_FOUND, "会话不存在，请新建会话")
        try:
            return Session.model_validate(self._read(path)["session"])
        except (KeyError, ValueError) as exc:
            raise AppException(ErrorCode.INTERNAL_ERROR, "会话文件格式不正确") from exc

    def load_messages(self, session_id: str) -> List[Message]:
        path = self._find_path(session_id)
        if path is None:
            raise AppException(ErrorCode.SESSION_NOT_FOUND, "会话不存在，请新建会话")
        try:
            return [Message.model_validate(item) for item in self._read(path).get("messages", [])]
        except ValueError as exc:
            raise AppException(ErrorCode.INTERNAL_ERROR, "会话消息格式不正确") from exc

    def list_all(self) -> List[Session]:
        sessions = []
        for path in sorted(self.base_dir.glob("*.json")):
            try:
                sessions.append(Session.model_validate(self._read(path)["session"]))
            except (AppException, KeyError, ValueError):
                # 单个损坏文件不应阻止其他会话恢复。
                continue
        return sessions


    def delete(self, session_id: str) -> None:
        """删除指定会话的本地持久化文件。"""
        path = self._find_path(session_id)
        if path is None:
            raise AppException(ErrorCode.SESSION_NOT_FOUND, "会话不存在，请新建会话")
        try:
            path.unlink()
        except OSError as exc:
            raise AppException(ErrorCode.INTERNAL_ERROR, "会话删除失败，请检查存储目录权限") from exc
