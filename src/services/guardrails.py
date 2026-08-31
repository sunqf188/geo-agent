"""P2-B / 白皮书 5.5：Token 预算与迭代上限护栏。

- TokenBudget：上下文管理器，累计估算 token，超预算即抛出 BudgetExceeded
- IterationGuard：限制单 Agent 推理/工具迭代次数，超上限抛出 IterationLimitExceeded
两者供 BaseAgent / Orchestrator 在运行期施加「成本 + 安全」双护栏。
"""
from __future__ import annotations

import sys, os
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from .compress import estimate_tokens as _est


class BudgetExceeded(RuntimeError):
    pass


class IterationLimitExceeded(RuntimeError):
    pass


class TokenBudget:
    def __init__(self, budget: int = 0):
        self.budget = int(budget)
        self.used = 0

    def add(self, tokens: int) -> None:
        self.used += int(tokens)
        if self.budget > 0 and self.used > self.budget:
            raise BudgetExceeded(
                f"Token 预算超限：已用 {self.used} / 预算 {self.budget}"
            )

    def add_text(self, text: str) -> None:
        self.add(_est(text))

    @property
    def exceeded(self) -> bool:
        return self.budget > 0 and self.used > self.budget


@contextmanager
def token_budget(budget: int = 0):
    tb = TokenBudget(budget)
    yield tb


def enforce_max_iterations(count: int, limit: int) -> None:
    if limit and count > limit:
        raise IterationLimitExceeded(
            f"迭代次数超限：{count} / 上限 {limit}"
        )
