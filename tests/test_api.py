# -*- coding: utf-8 -*-
"""接口层测试：模板 CRUD、会话管理、PDF 上传与多格式导出（不依赖外网与真实模型）。"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.memory.session_manager import SessionManager
from app.models.enums import MessageRole
from app.models.message import Message


class TemplateCrudTest(unittest.TestCase):
    """提示词模板增删改查；使用临时模板文件，避免污染真实配置。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "templates.json"
        seed = {
            "templates": [
                {
                    "template_id": "default",
                    "name": "默认",
                    "role_setting": "学习助手",
                    "constraints": ["诚实"],
                    "is_default": True,
                }
            ]
        }
        self.path.write_text(json.dumps(seed, ensure_ascii=False), encoding="utf-8")
        self.client = TestClient(app)
        self.patches = [
            patch("app.api.template._TEMPLATES_PATH", self.path),
            patch("app.api.template.get_session_manager", return_value=SessionManager(persist=False)),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(lambda: [item.stop() for item in self.patches])

    @staticmethod
    def _payload(template_id: str, name: str, default: bool = False) -> dict:
        return {
            "template_id": template_id,
            "name": name,
            "role_setting": "教练",
            "constraints": ["清晰"],
            "is_default": default,
        }

    def _ids(self) -> list:
        return [item["template_id"] for item in self.client.get("/api/templates").json()["data"]["items"]]

    def test_create_list_update_delete(self) -> None:
        created = self.client.post("/api/templates", json=self._payload("exam", "考试教练"))
        self.assertEqual(created.status_code, 200)
        self.assertIn("exam", self._ids())

        exam = next(i for i in self.client.get("/api/templates").json()["data"]["items"] if i["template_id"] == "exam")
        self.assertEqual(exam["role_setting"], "教练")
        self.assertEqual(exam["constraints"], ["清晰"])

        updated = self.client.put("/api/templates/exam", json=self._payload("exam", "考试教练V2"))
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["data"]["name"], "考试教练V2")

        deleted = self.client.delete("/api/templates/exam")
        self.assertEqual(deleted.status_code, 200)
        self.assertNotIn("exam", self._ids())

    def test_duplicate_and_default_protection(self) -> None:
        duplicate = self.client.post("/api/templates", json=self._payload("default", "重复"))
        self.assertEqual(duplicate.json()["code"], "INVALID_INPUT")
        delete_default = self.client.delete("/api/templates/default")
        self.assertEqual(delete_default.json()["code"], "INVALID_INPUT")


class SessionManageTest(unittest.TestCase):
    """会话重命名、置顶、删除；使用内存会话管理器隔离。"""

    def setUp(self) -> None:
        self.manager = SessionManager(persist=False)
        self.client = TestClient(app)
        self.patcher = patch("app.api.session.get_session_manager", return_value=self.manager)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_create_rename_pin_delete(self) -> None:
        session_id = self.client.post("/api/sessions").json()["data"]["session_id"]

        renamed = self.client.patch(f"/api/sessions/{session_id}/title", json={"title": "新名字"})
        self.assertEqual(renamed.json()["data"]["title"], "新名字")

        pinned = self.client.patch(f"/api/sessions/{session_id}/pin", json={"pinned": True})
        self.assertTrue(pinned.json()["data"]["pinned"])

        items = self.client.get("/api/sessions").json()["data"]["items"]
        self.assertTrue(any(i["session_id"] == session_id and i["title"] == "新名字" for i in items))

        deleted = self.client.delete(f"/api/sessions/{session_id}")
        self.assertTrue(deleted.json()["data"]["deleted"])
        self.assertEqual(self.client.get(f"/api/sessions/{session_id}").status_code, 400)


class PdfUploadTest(unittest.TestCase):
    """PDF 上传：类型、大小校验与正文提取。"""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_rejects_non_pdf(self) -> None:
        resp = self.client.post("/api/files/pdf", files={"file": ("a.txt", b"hello", "text/plain")})
        self.assertEqual(resp.status_code, 400)

    def test_rejects_oversized(self) -> None:
        oversized = b"%PDF-" + b"0" * (10 * 1024 * 1024 + 10)
        resp = self.client.post("/api/files/pdf", files={"file": ("big.pdf", oversized, "application/pdf")})
        self.assertEqual(resp.status_code, 400)

    def test_corrupt_pdf(self) -> None:
        resp = self.client.post(
            "/api/files/pdf", files={"file": ("bad.pdf", b"%PDF-1.4 broken body", "application/pdf")}
        )
        self.assertEqual(resp.status_code, 400)

    def test_successful_extraction(self) -> None:
        fake_page = MagicMock()
        fake_page.extract_text.return_value = "示例正文"
        fake_reader = MagicMock()
        fake_reader.is_encrypted = False
        fake_reader.pages = [fake_page]
        with patch("app.api.files.PdfReader", return_value=fake_reader):
            resp = self.client.post(
                "/api/files/pdf", files={"file": ("ok.pdf", b"%PDF-1.4 fake", "application/pdf")}
            )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()["data"]
        self.assertEqual(data["text"], "示例正文")
        self.assertEqual(data["pages"], 1)
        self.assertEqual(data["filename"], "ok.pdf")


class ExportFormatTest(unittest.TestCase):
    """导出接口：JSON 格式内容正确。"""

    def test_json_export(self) -> None:
        manager = SessionManager(persist=False)
        session_id = manager.create_session().session_id
        manager.append_message(session_id, Message(message_id="m1", role=MessageRole.USER, content="你好"))
        manager.append_message(session_id, Message(message_id="m2", role=MessageRole.ASSISTANT, content="收到"))
        with patch("app.api.export.get_session_manager", return_value=manager):
            resp = TestClient(app).post(f"/api/sessions/{session_id}/export?format=json")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("application/json", resp.headers["content-type"])
        body = resp.json()
        self.assertEqual(body["session"]["session_id"], session_id)
        self.assertEqual(len(body["messages"]), 2)


class ChatStreamApiTest(unittest.TestCase):
    """流式问答接口：返回 SSE 事件流。"""

    def test_stream_returns_sse_events(self) -> None:
        manager = SessionManager(persist=False)
        session_id = manager.create_session().session_id

        class FakeOrchestrator:
            def stream(self, **_kwargs):
                yield {"event": "thinking", "data": {"text": "思考中"}}
                yield {"event": "answer", "data": {"delta": "你好"}}
                yield {"event": "done", "data": {"session_id": session_id, "answer": "你好", "thinking": ["思考中"], "tool_calls": []}}

        with (
            patch("app.api.chat.get_session_manager", return_value=manager),
            patch("app.api.chat.get_orchestrator", return_value=FakeOrchestrator()),
        ):
            resp = TestClient(app).post("/api/chat", json={"session_id": session_id, "message": "hi", "stream": True})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/event-stream", resp.headers["content-type"])
        self.assertIn("event: thinking", resp.text)
        self.assertIn("event: answer", resp.text)
        self.assertIn("event: done", resp.text)


class ConfigApiTest(unittest.TestCase):
    """配置查询接口：返回模型配置且不泄露明文密钥。"""

    def test_returns_config_without_plaintext_key(self) -> None:
        from app.config import Settings
        import app.api.config as config_api

        settings = Settings(_env_file=None, llm_api_key="secret-key-123", llm_base_url="https://x/v1", llm_model="m1")
        with patch.object(config_api, "get_settings", return_value=settings):
            data = TestClient(app).get("/api/config").json()["data"]
        self.assertEqual(data["base_url"], "https://x/v1")
        self.assertEqual(data["model"], "m1")
        self.assertTrue(data["api_key_set"])
        self.assertEqual(data["api_key_masked"], "********")
        self.assertNotIn("secret-key-123", str(data))

    def test_no_key_case(self) -> None:
        from app.config import Settings
        import app.api.config as config_api

        settings = Settings(_env_file=None, llm_api_key=None)
        with patch.object(config_api, "get_settings", return_value=settings):
            data = TestClient(app).get("/api/config").json()["data"]
        self.assertFalse(data["api_key_set"])
        self.assertEqual(data["api_key_masked"], "")


if __name__ == "__main__":
    unittest.main(verbosity=2)