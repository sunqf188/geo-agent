"""豆包 (火山方舟) LLM 构建器。"""
from __future__ import annotations

from ..config import settings
from .openai_like import OpenAILikeLLM


def build() -> OpenAILikeLLM:
    return OpenAILikeLLM(
        model=settings.doubao_model,
        base_url=settings.doubao_base_url,
        api_key=settings.doubao_api_key,
        embedding_model=settings.embedding_model if settings.embedding_model != "default" else None,
    )
