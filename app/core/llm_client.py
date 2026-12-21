# -*- coding: utf-8 -*-
"""OpenAI 兼容的大模型客户端，使用 LangChain 发起对话与工具调用。"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

from app.config import Settings, get_settings
from app.core.exceptions import AppException, ErrorCode
from app.utils.logger import log_event
from app.utils.sanitizer import mask_secret

logger = logging.getLogger("app.llm")


class LLMClient:
    """封装 LangChain ChatOpenAI，统一模型配置、工具协议、重试和异常。"""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()

    def is_available(self) -> bool:
        """返回模型是否已配置；健康检查不额外消耗一次模型请求。"""
        return bool(
            self._settings.llm_api_key
            and self._settings.llm_api_key != "your-api-key-here"
            and "api.example.com" not in self._settings.llm_base_url
        )

    @staticmethod
    def _tool_schemas(tools: Optional[List[Any]]) -> List[Dict[str, Any]]:
        schemas = []
        for tool in tools or []:
            schema = tool.args_model.model_json_schema()
            # OpenAI 只接收 JSON Schema 字段，Pydantic 的 title 可以安全省略。
            schema.pop("title", None)
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": schema,
                    },
                }
            )
        return schemas

    @staticmethod
    def _to_langchain_messages(messages: List[Dict[str, Any]]) -> List[Any]:
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

        converted = []
        for item in messages:
            role = item.get("role", "user")
            content = item.get("content", "")
            if role == "system":
                converted.append(SystemMessage(content=content))
            elif role == "assistant":
                tool_calls = [
                    {
                        "id": call["id"],
                        "name": call["name"],
                        "args": call.get("arguments", {}),
                    }
                    for call in item.get("tool_calls", [])
                ]
                converted.append(AIMessage(content=content, tool_calls=tool_calls))
            elif role == "tool":
                converted.append(
                    ToolMessage(
                        content=str(content),
                        tool_call_id=item["tool_call_id"],
                        name=item.get("name"),
                    )
                )
            else:
                converted.append(HumanMessage(content=content))
        return converted

    @staticmethod
    def _content_text(content: Any) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(
                str(part.get("text", "")) if isinstance(part, dict) else str(part)
                for part in content
            )
        return str(content or "")

    @classmethod
    def _normalise_tool_calls(cls, response: Any) -> List[Dict[str, Any]]:
        raw_calls = response.tool_calls
        if not raw_calls:
            raw_calls = response.additional_kwargs.get("tool_calls", [])

        calls = []
        for index, call in enumerate(raw_calls):
            # 同时兼容 LangChain 标准结构和 OpenAI 原始结构。
            if "function" in call:
                function = call["function"]
                name = function.get("name", "")
                arguments = function.get("arguments", "{}")
                call_id = call.get("id") or f"call_{index}"
            else:
                name = call.get("name", "")
                arguments = call.get("args", {})
                call_id = call.get("id") or f"call_{index}"
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError as exc:
                    raise AppException(
                        ErrorCode.LLM_UNAVAILABLE,
                        "模型返回了无法解析的工具参数，请重试",
                        status_code=502,
                    ) from exc
            if not isinstance(arguments, dict):
                raise AppException(
                    ErrorCode.LLM_UNAVAILABLE,
                    "模型返回的工具参数格式不正确，请重试",
                    status_code=502,
                )
            calls.append({"id": call_id, "name": name, "arguments": arguments})
        return calls

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """发送对话请求，返回 ``{"content": str, "tool_calls": list}``。"""
        if not self.is_available():
            raise AppException(
                ErrorCode.LLM_UNAVAILABLE,
                "大模型尚未配置，请在 .env 中填写 LLM_API_KEY、LLM_BASE_URL 和 LLM_MODEL",
                status_code=503,
            )
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise AppException(
                ErrorCode.LLM_UNAVAILABLE,
                "缺少 langchain-openai 依赖，请重新安装 requirements.txt",
                status_code=503,
            ) from exc

        model = ChatOpenAI(
            model=self._settings.llm_model,
            api_key=self._settings.llm_api_key,
            base_url=self._settings.llm_base_url,
            timeout=self._settings.llm_timeout_seconds,
            temperature=0,
            max_retries=0,
        )
        schemas = self._tool_schemas(tools)
        if schemas:
            model = model.bind_tools(schemas)
        lc_messages = self._to_langchain_messages(messages)

        attempts = max(0, self._settings.llm_max_retry) + 1
        last_error: Optional[Exception] = None
        for attempt in range(attempts):
            try:
                response = model.invoke(lc_messages)
                return {
                    "content": self._content_text(response.content),
                    "tool_calls": self._normalise_tool_calls(response),
                }
            except AppException:
                raise
            except Exception as exc:  # 不同 OpenAI 兼容厂商的异常类型并不完全一致
                last_error = exc
                is_timeout = "timeout" in type(exc).__name__.lower()
                log_event(
                    logger,
                    logging.WARNING,
                    "llm_request_failed",
                    mask_secret(f"模型第 {attempt + 1} 次调用失败：{type(exc).__name__}: {exc}"),
                )
                if attempt + 1 < attempts:
                    time.sleep(min(0.5 * (2**attempt), 2.0))
                    continue
                if is_timeout:
                    raise AppException(
                        ErrorCode.LLM_TIMEOUT,
                        f"模型响应超时（{self._settings.llm_timeout_seconds} 秒），请稍后重试",
                        status_code=504,
                    ) from exc
                raise AppException(
                    ErrorCode.LLM_UNAVAILABLE,
                    "模型服务调用失败，请检查网络、模型配置和 API Key 后重试",
                    status_code=502,
                ) from exc
        raise AppException(ErrorCode.LLM_UNAVAILABLE, "模型服务调用失败", status_code=502) from last_error
