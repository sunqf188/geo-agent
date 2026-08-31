"""智谱 GLM（BigModel OpenAI 兼容网关）LLM 构建器。"""
from __future__ import annotations

from ..config import settings
from .openai_like import OpenAILikeLLM


def build() -> OpenAILikeLLM:
    return OpenAILikeLLM(
        model=settings.zhipu_model,
        base_url=settings.zhipu_base_url,
        api_key=settings.zhipu_api_key,
        embedding_model=settings.embedding_model if settings.embedding_model != "default" else None,
    )
