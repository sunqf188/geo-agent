"""LLM 抽象基类：所有模型供应商统一实现 chat / embed。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List


class BaseLLM(ABC):
    def __init__(self, model: str = "", base_url: str = "", api_key: str = ""):
        self.model = model
        self.base_url = base_url
        self.api_key = api_key

    @abstractmethod
    def chat(self, system: str, user: str, temperature: float = 0.7, task: str = "") -> str:
        """对话补全，task 用于 Mock 模式的分支识别。"""
        raise NotImplementedError

    @abstractmethod
    def embed(self, texts: List[str]) -> List[List[float]]:
        """文本向量化。"""
        raise NotImplementedError
