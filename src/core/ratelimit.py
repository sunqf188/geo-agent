"""P9-A2：调用频次限流（per-tenant / 按客户端兜底）。

轻量内存令牌桶，零外部依赖；生产可经配置关闭或替换为 slowapi。
用于「统一管控 token 消耗、调用频次」——超频返回 429。
"""
from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_calls: int = 120, window: int = 60) -> None:
        self.max_calls = max_calls
        self.window = window
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        dq = self._hits[key]
        while dq and dq[0] <= now - self.window:
            dq.popleft()
        if len(dq) >= self.max_calls:
            return False
        dq.append(now)
        return True

    def reset(self) -> None:
        self._hits.clear()


# 默认每分钟 120 次（单租户/单 IP 维度），可经测试 monkeypatch 调小
limiter = RateLimiter()
