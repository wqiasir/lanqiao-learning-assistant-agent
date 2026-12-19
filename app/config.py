# -*- coding: utf-8 -*-
"""应用配置加载：从环境变量注入，密钥不硬编码（对应 design 2.1.2）。"""
from __future__ import annotations

import warnings
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置项，来源为环境变量或 .env 文件。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ===== 大模型服务 =====
    llm_api_key: Optional[str] = None
    llm_base_url: str = "https://api.example.com/v1"
    llm_model: str = "gpt-3.5-turbo"

    # ===== 超时与重试 =====
    llm_timeout_seconds: int = 30
    llm_max_retry: int = 1

    # ===== 知识库与会话存储 =====
    knowledge_base_dir: str = "data/knowledge_base"
    session_storage_dir: str = "data/sessions"
    doc_retrieve_top_k: int = 5


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例；必填项缺失时输出告警，但不硬编码任何密钥。"""
    settings = Settings()
    if not settings.llm_api_key:
        warnings.warn(
            "未检测到 LLM_API_KEY，请在环境变量或 .env 中配置后再使用大模型能力。",
            RuntimeWarning,
        )
    return settings