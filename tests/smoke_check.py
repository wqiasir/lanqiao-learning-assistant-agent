# -*- coding: utf-8 -*-
"""冒烟测试：验证模块导入、接口契约与关键工程结构（不启动真实服务器）。

运行方式（在项目根目录）：
    python -m unittest tests.smoke_check -v
"""
import importlib
import os
import sys
import unittest

# 允许以脚本或模块方式运行时都能定位到项目根
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MODULES = [
    "app.config",
    "app.utils.logger",
    "app.utils.sanitizer",
    "app.core.exceptions",
    "app.models.enums",
    "app.models.session",
    "app.models.message",
    "app.models.tool_call",
    "app.models.template",
    "app.models.knowledge_doc",
    "app.models.schemas",
    "app.tools.base",
    "app.tools.registry",
    "app.tools.calculator",
    "app.tools.doc_retriever",
    "app.tools.code_explainer",
    "app.core.llm_client",
    "app.core.prompt",
    "app.core.agent",
    "app.memory.session_manager",
    "app.memory.storage",
    "app.api.deps",
    "app.api.chat",
    "app.api.session",
    "app.api.template",
    "app.api.export",
    "app.main",
]

EXPECTED_PATHS = {
    "/api/chat",
    "/api/sessions",
    "/api/sessions/{session_id}",
    "/api/sessions/{session_id}/messages",
    "/api/sessions/{session_id}/export",
    "/api/templates",
    "/api/sessions/{session_id}/template",
    "/api/health",
}


class SmokeTest(unittest.TestCase):
    def test_all_modules_importable(self):
        for name in MODULES:
            with self.subTest(module=name):
                importlib.import_module(name)

    def test_openapi_contains_all_paths(self):
        from app.main import app

        paths = set(app.openapi().get("paths", {}).keys())
        missing = EXPECTED_PATHS - paths
        self.assertEqual(missing, set(), f"缺少路由: {missing}")

    def test_contract_envelope(self):
        from fastapi.testclient import TestClient

        from app.main import app

        client = TestClient(app)
        health = client.get("/api/health").json()
        self.assertEqual(health["code"], 0)
        self.assertEqual(health["data"]["status"], "ok")

        sid = client.post("/api/sessions").json()["data"]["session_id"]
        chat = client.post("/api/chat", json={"session_id": sid, "message": "你好"}).json()
        self.assertEqual(chat["code"], 0)
        self.assertIn("answer", chat["data"])

        # 错误映射：会话不存在
        not_found = client.get("/api/sessions/nonexistent")
        self.assertEqual(not_found.status_code, 400)
        self.assertEqual(not_found.json()["code"], "SESSION_NOT_FOUND")

    def test_files_and_dirs(self):
        files = [
            "README.md",
            "requirements.txt",
            ".env.example",
            "docs/architecture.md",
            "docs/api.md",
            "static/index.html",
        ]
        dirs = [
            "app/api", "app/core", "app/tools", "app/memory", "app/models",
            "app/prompts", "app/utils", "static/css", "static/js",
            "data/knowledge_base", "data/sessions", "tests", "docs",
        ]
        for f in files:
            with self.subTest(file=f):
                self.assertTrue(os.path.isfile(f), f"缺少文件: {f}")
        for d in dirs:
            with self.subTest(dir=d):
                self.assertTrue(os.path.isdir(d), f"缺少目录: {d}")


if __name__ == "__main__":
    unittest.main(verbosity=2)