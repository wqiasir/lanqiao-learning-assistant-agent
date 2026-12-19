# -*- coding: utf-8 -*-
"""工具抽象基类：工具热插拔扩展点（对应 design 2.1.3）。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Type

from pydantic import BaseModel


class BaseTool(ABC):
    """所有工具的抽象基类。新增工具只需继承本类并注册到 ToolRegistry。"""

    name: str = ""
    description: str = ""
    args_model: Type[BaseModel] = BaseModel

    @abstractmethod
    def run(self, **kwargs: Any) -> Any:
        """执行工具逻辑；骨架阶段子类默认抛出 NotImplementedError。"""
        raise NotImplementedError("工具尚未实现具体业务逻辑")