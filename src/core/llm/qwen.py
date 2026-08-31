"""通义千问 (阿里云 DashScope) LLM 构建器。"""
from __future__ import annotations

from ..config import settings
from .openai_like import OpenAILikeLLM


def build() -> OpenAILikeLLM:
    return OpenAILikeLLM(
        model=settings.qwen_model,
        base_url=settings.qwen_base_url,
        api_key=settings.qwen_api_key,
        embedding_model=settings.embedding_model if settings.embedding_model != "default" else None,
    )
