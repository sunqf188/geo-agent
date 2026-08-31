"""Kimi (月之暗面 Moonshot) LLM 构建器。"""
from __future__ import annotations

from ..config import settings
from .openai_like import OpenAILikeLLM


def build() -> OpenAILikeLLM:
    return OpenAILikeLLM(
        model=settings.kimi_model,
        base_url=settings.kimi_base_url,
        api_key=settings.kimi_api_key,
        embedding_model=settings.embedding_model if settings.embedding_model != "default" else None,
    )
