"""OpenAI 兼容供应商接入：豆包/通义/DeepSeek/Kimi 均提供 OpenAI 兼容端点。

embedding 端点各厂商支持度不同；使用真实供应商时请确保 EMBEDDING_MODEL 指向可用端点，
否则 RAG 检索会失败（Mock 模式不依赖此能力，可零配置运行）。
"""
from __future__ import annotations

from typing import List

from langchain_core.messages import HumanMessage, SystemMessage

from .base import BaseLLM


class OpenAILikeLLM(BaseLLM):
    def __init__(self, model: str, base_url: str, api_key: str, embedding_model: str | None = None):
        super().__init__(model, base_url, api_key)
        # 惰性导入：避免 Mock 零依赖模式被 langchain_openai 缺失拖崩
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings

        self._chat = ChatOpenAI(
            model=model,
            base_url=base_url,
            api_key=api_key,
            temperature=0.7,
        )
        self._emb = OpenAIEmbeddings(
            model=embedding_model or model,
            openai_api_base=base_url,
            openai_api_key=api_key,
        )

    def chat(self, system: str, user: str, temperature: float = 0.7, task: str = "") -> str:
        if temperature != 0.7:
            self._chat.temperature = temperature
        msg = self._chat.invoke(
            [SystemMessage(content=system), HumanMessage(content=user)]
        )
        return msg.content

    def embed(self, texts: List[str]) -> List[List[float]]:
        return self._emb.embed_documents(texts)
