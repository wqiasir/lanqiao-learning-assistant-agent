# -*- coding: utf-8 -*-
"""核心闭环单元测试；模型使用 Fake，不需要 API Key 或网络。"""
from __future__ import annotations

import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from app.config import Settings
from app.core.agent import AgentOrchestrator
from app.core.exceptions import AppException, ErrorCode
from app.core.llm_client import LLMClient
from app.memory.session_manager import SessionManager
from app.memory.storage import SessionStorage
from app.models.enums import MessageRole, SessionStatus
from app.models.message import Message
from app.tools.calculator import CalculatorTool
from app.tools.code_explainer import CodeExplainerTool
from app.tools.doc_retriever import DocRetrieverTool
from app.tools.registry import ToolRegistry


class FakeLLM:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def chat(self, messages, tools=None):
        self.requests.append({"messages": messages, "tools": tools})
        return self.responses.pop(0)


class CalculatorTest(unittest.TestCase):
    def setUp(self):
        self.tool = CalculatorTool()

    def test_arithmetic_and_functions(self):
        self.assertEqual(self.tool.run(expression="123×456")["result"], 56088)
        self.assertEqual(self.tool.run(expression="sqrt(16) + 2^3")["result"], 12.0)
        self.assertEqual(self.tool.run(expression="round(pi, 2)")["result"], 3.14)

    def test_rejects_code_execution(self):
        for expression in ("__import__('os').system('echo bad')", "open('x')", "(1).__class__"):
            with self.subTest(expression=expression), self.assertRaises(AppException) as ctx:
                self.tool.run(expression=expression)
            self.assertEqual(ctx.exception.code, ErrorCode.TOOL_INVALID_ARGS)


class RetrieverTest(unittest.TestCase):
    def test_retrieves_relevant_chunk_and_reports_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "python.md").write_text(
                "Python 基础\n\n列表的 append 方法用于在末尾添加一个元素。", encoding="utf-8"
            )
            tool = DocRetrieverTool(directory)
            result = tool.run(query="列表如何添加元素")
            self.assertTrue(result["found"])
            self.assertEqual(result["results"][0]["source"], "python.md")
            missing = tool.run(query="量子引力")
            self.assertFalse(missing["found"])


class RegistryTest(unittest.TestCase):
    def test_invalid_arguments_have_readable_error(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        with self.assertRaises(AppException) as ctx:
            registry.execute("calculator", {})
        self.assertEqual(ctx.exception.code, ErrorCode.TOOL_INVALID_ARGS)
        self.assertIn("expression", ctx.exception.message)


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.sessions = SessionManager(persist=False)
        self.session_id = self.sessions.create_session().session_id
        self.registry = ToolRegistry()
        self.registry.register(CalculatorTool())

    def test_tool_call_loop_and_memory(self):
        llm = FakeLLM([
            {"content": "", "tool_calls": [{"id": "c1", "name": "calculator", "arguments": {"expression": "123*456"}}]},
            {"content": "123 × 456 = 56088。", "tool_calls": []},
        ])
        agent = AgentOrchestrator(
            llm_client=llm, tool_registry=self.registry, session_manager=self.sessions
        )
        result = agent.handle(self.session_id, "123 乘 456 等于多少？")
        self.assertEqual(result.answer, "123 × 456 = 56088。")
        self.assertEqual(result.tool_calls[0].tool_name, "calculator")
        self.assertIn("56088", result.tool_calls[0].result)
        self.assertEqual(len(llm.requests), 2)
        tool_message = llm.requests[1]["messages"][-1]
        self.assertEqual(tool_message["role"], "tool")
        self.assertEqual(tool_message["tool_call_id"], "c1")
        self.assertIn("56088", tool_message["content"])
        self.assertTrue(any("calculator" in step for step in result.thinking))

    def test_failed_tool_is_fed_back_without_crashing(self):
        llm = FakeLLM([
            {"content": "", "tool_calls": [{"id": "c2", "name": "calculator", "arguments": {"expression": "open('x')"}}]},
            {"content": "表达式不安全，无法计算。", "tool_calls": []},
        ])
        agent = AgentOrchestrator(
            llm_client=llm, tool_registry=self.registry, session_manager=self.sessions
        )
        result = agent.handle(self.session_id, "请计算")
        self.assertEqual(result.tool_calls[0].status.value, "failed")
        self.assertIn("TOOL_INVALID_ARGS", llm.requests[1]["messages"][-1]["content"])

    def test_empty_message_is_rejected(self):
        agent = AgentOrchestrator(
            llm_client=FakeLLM([]), tool_registry=self.registry, session_manager=self.sessions
        )
        with self.assertRaises(AppException) as ctx:
            agent.handle(self.session_id, "   ")
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)


class AgentStreamTest(unittest.TestCase):
    def setUp(self):
        self.sessions = SessionManager(persist=False)
        self.session_id = self.sessions.create_session().session_id
        self.registry = ToolRegistry()
        self.registry.register(CalculatorTool())

    def test_stream_events_and_answer(self):
        llm = FakeLLM([
            {"content": "", "tool_calls": [{"id": "c1", "name": "calculator", "arguments": {"expression": "1+1"}}]},
            {"content": "1+1=2。", "tool_calls": []},
        ])
        agent = AgentOrchestrator(llm_client=llm, tool_registry=self.registry, session_manager=self.sessions)
        events = list(agent.stream(self.session_id, "1 加 1 等于多少"))
        types = [event["event"] for event in events]
        self.assertIn("thinking", types)
        self.assertIn("tool_call", types)
        self.assertIn("answer", types)
        self.assertEqual(types[-1], "done")
        answer = "".join(e["data"]["delta"] for e in events if e["event"] == "answer")
        self.assertEqual(answer, "1+1=2。")
        done = events[-1]["data"]
        self.assertEqual(done["answer"], "1+1=2。")
        self.assertEqual(done["tool_calls"][0]["tool_name"], "calculator")

    def test_stream_error_on_empty(self):
        agent = AgentOrchestrator(llm_client=FakeLLM([]), tool_registry=self.registry, session_manager=self.sessions)
        events = list(agent.stream(self.session_id, "   "))
        self.assertEqual(events[0]["event"], "error")
        self.assertEqual(events[0]["data"]["code"], "INVALID_INPUT")


class LLMConfigurationTest(unittest.TestCase):
    def test_missing_key_returns_friendly_error(self):
        client = LLMClient()
        if not client.is_available():
            with self.assertRaises(AppException) as ctx:
                client.chat([{"role": "user", "content": "hello"}])
            self.assertEqual(ctx.exception.code, ErrorCode.LLM_UNAVAILABLE)

class _FakeResponse:
    content = "好的"
    additional_kwargs = {}
    tool_calls = [{"id": "call-1", "name": "calculator", "args": {"expression": "1+1"}}]


class _FakeChatModel:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.bound_tools = None

    def bind_tools(self, tools):
        self.bound_tools = tools
        return self

    def invoke(self, messages):
        if self.error:
            raise self.error
        return self.response


class LLMClientTest(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(
            _env_file=None,
            llm_api_key="test-key",
            llm_base_url="http://localhost:1234/v1",
            llm_model="test-model",
            llm_max_retry=0,
        )

    def test_langchain_response_is_normalised(self):
        fake = _FakeChatModel(response=_FakeResponse())
        with patch("langchain_openai.ChatOpenAI", return_value=fake):
            result = LLMClient(self.settings).chat(
                [{"role": "user", "content": "计算 1+1"}], tools=[CalculatorTool()]
            )
        self.assertEqual(result["content"], "好的")
        self.assertEqual(result["tool_calls"][0]["arguments"], {"expression": "1+1"})
        self.assertEqual(fake.bound_tools[0]["function"]["name"], "calculator")

    def test_timeout_has_specific_error_code(self):
        fake = _FakeChatModel(error=TimeoutError("timed out"))
        with patch("langchain_openai.ChatOpenAI", return_value=fake):
            with self.assertRaises(AppException) as ctx:
                LLMClient(self.settings).chat([{"role": "user", "content": "hello"}])
        self.assertEqual(ctx.exception.code, ErrorCode.LLM_TIMEOUT)
class SessionPersistenceTest(unittest.TestCase):
    def test_save_restore_clear_and_template_switch(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = SessionManager(storage=SessionStorage(directory))
            session = manager.create_session()
            manager.append_message(
                session.session_id,
                Message(message_id="m1", role=MessageRole.USER, content="FastAPI 怎么用"),
            )
            manager.append_message(
                session.session_id,
                Message(message_id="m2", role=MessageRole.ASSISTANT, content="使用 Uvicorn 启动。"),
            )
            files = list(Path(directory).glob("*.json"))
            self.assertEqual(len(files), 1)
            self.assertIn("FastAPI", files[0].name)

            restored = SessionManager(storage=SessionStorage(directory))
            self.assertEqual(len(restored.list_messages(session.session_id)), 2)
            restored.update_template(session.session_id, "exam_coach")
            self.assertEqual(restored.get_session(session.session_id).bound_template_id, "exam_coach")
            restored.clear_history(session.session_id)

            reloaded = SessionManager(storage=SessionStorage(directory))
            self.assertEqual(reloaded.get_session(session.session_id).status, SessionStatus.CLEARED)
            self.assertEqual(reloaded.list_messages(session.session_id), [])


class CodeExplainerTest(unittest.TestCase):
    def test_python_ast_summary_without_execution(self):
        result = CodeExplainerTool().run(
            code='import math\n\ndef area(radius):\n    """计算圆面积"""\n    return math.pi * radius ** 2\n',
            language="python",
        )
        self.assertFalse(result["executed"])
        self.assertIn("area", result["summary"])
        self.assertIn("math.pi", result["summary"])
        self.assertEqual(result["imports"], ["math"])

    def test_syntax_error_is_readable(self):
        with self.assertRaises(AppException) as ctx:
            CodeExplainerTool().run(code="def broken(:", language="python")
        self.assertEqual(ctx.exception.code, ErrorCode.TOOL_INVALID_ARGS)


class ExportApiTest(unittest.TestCase):
    def test_markdown_contains_messages_and_tool_records(self):
        from fastapi.testclient import TestClient
        from app.main import app

        manager = SessionManager(persist=False)
        session = manager.create_session()
        manager.append_message(
            session.session_id,
            Message(message_id="m1", role=MessageRole.USER, content="测试导出"),
        )
        manager.append_message(
            session.session_id,
            Message(message_id="m2", role=MessageRole.ASSISTANT, content="导出成功"),
        )
        with patch("app.api.export.get_session_manager", return_value=manager):
            response = TestClient(app).post(f"/api/sessions/{session.session_id}/export")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/markdown", response.headers["content-type"])
        self.assertIn("测试导出", response.text)
        self.assertIn("导出成功", response.text)

if __name__ == "__main__":
    unittest.main(verbosity=2)
