"""P2-B / 白皮书 5.4：LLM 语义缓存包装器。

将任意 BaseLLM 包装为带语义缓存的 LLM：相同/相似问题直接命中缓存，
不重复调用底层模型，从而降低 token 成本。仅在 settings.semantic_cache_enabled 时启用。
"""
from __future__ import annotations

from typing import List

from ..config import settings
from .base import BaseLLM
from ...services.semantic_cache import default_cache, cache_call
from ...services.guardrails import TokenBudget


class CachingLLM(BaseLLM):
    def __init__(self, inner: BaseLLM, token_budget: int = 0):
        super().__init__(model=inner.model, base_url=inner.base_url, api_key=inner.api_key)
        self.inner = inner
        self.token_budget = token_budget
        self._budget = TokenBudget(token_budget)

    def chat(self, system: str, user: str, temperature: float = 0.7, task: str = "") -> str:
        # G2：Token 预算护栏 —— 超预算直接短路，避免继续燃烧 token（防死循环/预算刺客）
        if self.token_budget and self._budget.exceeded:
            return "（已达到 Token 预算上限，已停止本次生成以控制成本）"
        key = f"{task}||{system}||{user}"

        def _do() -> str:
            return self.inner.chat(system, user, temperature=temperature, task=task)

        result = cache_call(_do, key)
        try:
            # 预算计入输入 + 输出，便于后续调用及时触发短路
            self._budget.add_text(system + user)
            self._budget.add_text(str(result))
        except Exception:
            pass
        return result

    def embed(self, texts: List[str]) -> List[List[float]]:
        return self.inner.embed(texts)
