# -*- coding: utf-8 -*-
"""Agent 编排：模型决策、工具调用循环、历史记忆与过程记录。"""
from __future__ import annotations

import json
import time
import uuid
from typing import TYPE_CHECKING, Any, Dict, Iterator, List, Optional

from app.core.exceptions import AppException, ErrorCode
from app.core.llm_client import LLMClient
from app.core.prompt import PromptBuilder
from app.models.enums import MessageRole, ToolCallStatus
from app.models.message import Message
from app.models.schemas import ChatResponse, ToolCallView
from app.models.tool_call import ToolCall
from app.tools.registry import ToolRegistry

if TYPE_CHECKING:
    from app.memory.session_manager import SessionManager


class AgentOrchestrator:
    """驱动“历史上下文 → 模型决策 → 工具 → 最终回答”的完整闭环。"""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        tool_registry: Optional[ToolRegistry] = None,
        session_manager: Optional["SessionManager"] = None,
        max_tool_rounds: int = 5,
    ) -> None:
        if session_manager is None:
            from app.memory.session_manager import SessionManager

            session_manager = SessionManager()
        self.llm_client = llm_client or LLMClient()
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.tool_registry = tool_registry or ToolRegistry()
        self.session_manager = session_manager
        self.max_tool_rounds = max_tool_rounds

    @staticmethod
    def _new_message(role: MessageRole, content: str, tool_call: Optional[ToolCall] = None) -> Message:
        return Message(
            message_id=f"m-{uuid.uuid4().hex[:12]}",
            role=role,
            content=content,
            tool_call=tool_call,
        )

    def _build_messages(self, session_id: str, system_prompt: str) -> List[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for item in self.session_manager.list_messages(session_id):
            # 工具中间过程单独保存用于展示；历史只回放稳定的用户/助手文本，
            # 避免把不完整的工具协议消息发送给不同模型厂商。
            if item.role in (MessageRole.USER, MessageRole.ASSISTANT) and item.content:
                messages.append({"role": item.role.value, "content": item.content})
        return messages

    def handle(
        self,
        session_id: str,
        message: str,
        template_id: Optional[str] = None,
        document_context: Optional[Dict[str, str]] = None,
    ) -> ChatResponse:
        """处理一次问答；工具失败会回喂模型，单个工具异常不会中断请求。"""
        content = message.strip()
        if not content:
            raise AppException(ErrorCode.INVALID_INPUT, "问题内容不能为空")
        session = self.session_manager.get_session(session_id)
        selected_template = template_id or session.bound_template_id
        template = self.prompt_builder.load_template(selected_template)
        system_prompt = self.prompt_builder.build_system_prompt(template)
        if document_context:
            system_prompt += (
                "\n[本轮用户上传的 PDF 资料]\n文件名："
                + document_context["filename"]
                + "\n请结合资料回答本轮问题，不要声称已读取其他未提供的文件。\n<document>\n"
                + document_context["content"]
                + "\n</document>"
            )

        self.session_manager.append_message(
            session_id, self._new_message(MessageRole.USER, content)
        )
        messages = self._build_messages(session_id, system_prompt)
        thinking: List[str] = []
        call_views: List[ToolCallView] = []

        for round_number in range(1, self.max_tool_rounds + 1):
            response = self.llm_client.chat(
                messages, tools=self.tool_registry.list_tool_instances()
            )
            tool_calls = response.get("tool_calls") or []
            if not tool_calls:
                answer = str(response.get("content") or "").strip()
                if not answer:
                    raise AppException(
                        ErrorCode.LLM_UNAVAILABLE,
                        "模型未返回有效回答，请重试",
                        status_code=502,
                    )
                thinking.append(f"第 {round_number} 轮：无需继续调用工具，整理并输出回答")
                self.session_manager.append_message(
                    session_id, self._new_message(MessageRole.ASSISTANT, answer)
                )
                return ChatResponse(
                    session_id=session_id,
                    answer=answer,
                    thinking=thinking,
                    tool_calls=call_views,
                )

            names = "、".join(call.get("name", "未知工具") for call in tool_calls)
            thinking.append(f"第 {round_number} 轮：模型决定调用 {names}")
            messages.append(
                {"role": "assistant", "content": response.get("content", ""), "tool_calls": tool_calls}
            )

            for call in tool_calls:
                name = call.get("name", "")
                arguments = call.get("arguments", {})
                call_id = call.get("id") or f"call-{uuid.uuid4().hex[:8]}"
                started = time.perf_counter()
                try:
                    raw_result = self.tool_registry.execute(name, arguments)
                    result_text = (
                        raw_result
                        if isinstance(raw_result, str)
                        else json.dumps(raw_result, ensure_ascii=False, default=str)
                    )
                    status = ToolCallStatus.SUCCESS
                except AppException as exc:
                    status = (
                        ToolCallStatus.TIMEOUT
                        if exc.code == ErrorCode.TOOL_TIMEOUT
                        else ToolCallStatus.FAILED
                    )
                    result_text = f"工具调用失败（{exc.code.value}）：{exc.message}"
                duration_ms = max(0, round((time.perf_counter() - started) * 1000))
                record = ToolCall(
                    tool_call_id=call_id,
                    tool_name=name or "unknown",
                    arguments=arguments,
                    result=result_text or "工具未返回内容",
                    status=status,
                    duration_ms=duration_ms,
                )
                call_views.append(ToolCallView.model_validate(record.model_dump()))
                self.session_manager.append_message(
                    session_id,
                    self._new_message(MessageRole.TOOL, result_text, tool_call=record),
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "name": name,
                        "content": result_text,
                    }
                )

        raise AppException(
            ErrorCode.LLM_UNAVAILABLE,
            f"工具调用超过 {self.max_tool_rounds} 轮上限，请缩小问题范围后重试",
            status_code=502,
        )
    @staticmethod
    def _chunk(text: str, size: int = 6) -> Iterator[str]:
        """把最终回答切分为小块，供流式逐段推送。"""
        for index in range(0, len(text), size):
            yield text[index:index + size]

    def stream(
        self,
        session_id: str,
        message: str,
        template_id: Optional[str] = None,
        document_context: Optional[Dict[str, str]] = None,
    ) -> Iterator[Dict[str, Any]]:
        """流式处理一次问答，按 thinking/tool_call/answer/error/done 事件产出过程。"""
        content = message.strip()
        if not content:
            yield {"event": "error", "data": {"code": ErrorCode.INVALID_INPUT.value, "message": "问题内容不能为空"}}
            return
        try:
            session = self.session_manager.get_session(session_id)
        except AppException as exc:
            yield {"event": "error", "data": {"code": exc.code.value, "message": exc.message}}
            return

        selected_template = template_id or session.bound_template_id
        template = self.prompt_builder.load_template(selected_template)
        system_prompt = self.prompt_builder.build_system_prompt(template)
        if document_context:
            system_prompt += (
                "\n[本轮用户上传的 PDF 资料]\n文件名："
                + document_context["filename"]
                + "\n请结合资料回答本轮问题，不要声称已读取其他未提供的文件。\n<document>\n"
                + document_context["content"]
                + "\n</document>"
            )
        self.session_manager.append_message(session_id, self._new_message(MessageRole.USER, content))
        messages = self._build_messages(session_id, system_prompt)
        thinking: List[str] = []
        call_views: List[ToolCallView] = []
        try:
            for round_number in range(1, self.max_tool_rounds + 1):
                response = self.llm_client.chat(messages, tools=self.tool_registry.list_tool_instances())
                tool_calls = response.get("tool_calls") or []
                if not tool_calls:
                    answer = str(response.get("content") or "").strip()
                    if not answer:
                        raise AppException(
                            ErrorCode.LLM_UNAVAILABLE, "模型未返回有效回答，请重试", status_code=502
                        )
                    step = f"第 {round_number} 轮：无需继续调用工具，整理并输出回答"
                    thinking.append(step)
                    yield {"event": "thinking", "data": {"text": step}}
                    for delta in self._chunk(answer):
                        yield {"event": "answer", "data": {"delta": delta}}
                    self.session_manager.append_message(
                        session_id, self._new_message(MessageRole.ASSISTANT, answer)
                    )
                    yield {
                        "event": "done",
                        "data": {
                            "session_id": session_id,
                            "answer": answer,
                            "thinking": thinking,
                            "tool_calls": [view.model_dump(mode="json") for view in call_views],
                        },
                    }
                    return

                names = "、".join(call.get("name", "未知工具") for call in tool_calls)
                step = f"第 {round_number} 轮：模型决定调用 {names}"
                thinking.append(step)
                yield {"event": "thinking", "data": {"text": step}}
                messages.append(
                    {"role": "assistant", "content": response.get("content", ""), "tool_calls": tool_calls}
                )

                for call in tool_calls:
                    name = call.get("name", "")
                    arguments = call.get("arguments", {})
                    call_id = call.get("id") or f"call-{uuid.uuid4().hex[:8]}"
                    started = time.perf_counter()
                    try:
                        raw_result = self.tool_registry.execute(name, arguments)
                        result_text = (
                            raw_result
                            if isinstance(raw_result, str)
                            else json.dumps(raw_result, ensure_ascii=False, default=str)
                        )
                        status = ToolCallStatus.SUCCESS
                    except AppException as exc:
                        status = (
                            ToolCallStatus.TIMEOUT
                            if exc.code == ErrorCode.TOOL_TIMEOUT
                            else ToolCallStatus.FAILED
                        )
                        result_text = f"工具调用失败（{exc.code.value}）：{exc.message}"
                    duration_ms = max(0, round((time.perf_counter() - started) * 1000))
                    record = ToolCall(
                        tool_call_id=call_id,
                        tool_name=name or "unknown",
                        arguments=arguments,
                        result=result_text or "工具未返回内容",
                        status=status,
                        duration_ms=duration_ms,
                    )
                    view = ToolCallView.model_validate(record.model_dump())
                    call_views.append(view)
                    self.session_manager.append_message(
                        session_id, self._new_message(MessageRole.TOOL, result_text, tool_call=record)
                    )
                    messages.append(
                        {"role": "tool", "tool_call_id": call_id, "name": name, "content": result_text}
                    )
                    yield {"event": "tool_call", "data": view.model_dump(mode="json")}

            raise AppException(
                ErrorCode.LLM_UNAVAILABLE,
                f"工具调用超过 {self.max_tool_rounds} 轮上限，请缩小问题范围后重试",
                status_code=502,
            )
        except AppException as exc:
            yield {"event": "error", "data": {"code": exc.code.value, "message": exc.message}}
        except Exception:
            yield {"event": "error", "data": {"code": ErrorCode.INTERNAL_ERROR.value, "message": "系统繁忙，请稍后重试"}}
