"""P2-B / 白皮书 5.4：语义缓存（LRU + 向量相似命中），拦截重复 LLM / 检索调用。

对相同 / 高度相似的问题直接从缓存返回，避免重复消耗 token。
- SemanticCache：内存 LRU，按查询向量的余弦相似度命中（阈值可配）
- cache_call(fn, key_text, **kw)：包装任意可调用（LLM.chat / 检索函数）
- default_cache：全局默认实例，供 factory 的 CachingLLM 使用
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional

import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _cosine(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class SemanticCache:
    def __init__(self, capacity: int = 256, threshold: float = 0.92):
        self.capacity = capacity
        self.threshold = threshold
        self._store: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def _embed(self, text: str) -> Optional[List[float]]:
        try:
            from ..core.llm.factory import get_embed_llm

            return get_embed_llm().embed([text])[0]
        except Exception:
            return None

    def get(self, key_text: str) -> Optional[Any]:
        vec = self._embed(key_text)
        with self._lock:
            if vec is None:
                # 无 embedding 能力时退化为精确字符串匹配
                if key_text in self._store:
                    self._store.move_to_end(key_text)
                    self.hits += 1
                    return self._store[key_text]["value"]
                self.misses += 1
                return None
            best_key, best_val, best_sim = None, None, -1.0
            for k, item in self._store.items():
                sim = _cosine(vec, item["vec"])
                if sim > best_sim:
                    best_sim, best_key, best_val = sim, k, item["value"]
            if best_key is not None and best_sim >= self.threshold:
                self._store.move_to_end(best_key)
                self.hits += 1
                return best_val
            self.misses += 1
            return None

    def put(self, key_text: str, value: Any) -> None:
        vec = self._embed(key_text)
        if vec is None:
            return
        with self._lock:
            self._store[key_text] = {"vec": vec, "value": value}
            self._store.move_to_end(key_text)
            while len(self._store) > self.capacity:
                self._store.popitem(last=False)

    def stats(self) -> Dict[str, int]:
        return {"hits": self.hits, "misses": self.misses, "size": len(self._store)}

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self.hits = 0
            self.misses = 0


def _build_default() -> SemanticCache:
    from ..core.config import settings

    return SemanticCache(capacity=settings.semantic_cache_size,
                         threshold=settings.semantic_cache_threshold)


default_cache = _build_default()


def cache_call(fn: Callable[..., Any], key_text: str, cache: Optional[SemanticCache] = None, **kwargs: Any) -> Any:
    """包装任意可调用：命中语义缓存直接返回，否则执行并回写。"""
    c = cache or default_cache
    hit = c.get(key_text)
    if hit is not None:
        return hit
    result = fn(**kwargs)
    try:
        c.put(key_text, result)
    except Exception:
        pass
    return result
