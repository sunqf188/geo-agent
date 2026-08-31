"""P2-B / 白皮书 5 验证：工具输出压缩、语义缓存、Token 预算/迭代护栏。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import settings
from src.services.compress import compress_messages, estimate_tokens, preprocess_tool_output
from src.services.guardrails import BudgetExceeded, IterationLimitExceeded, TokenBudget, enforce_max_iterations
from src.services.semantic_cache import SemanticCache, cache_call


def test_estimate_tokens():
    assert estimate_tokens("") == 0
    assert estimate_tokens("hello world") > 0


def test_preprocess_truncates():
    big = "甲" * 10000
    out = preprocess_tool_output(big, max_chars=500)
    assert len(out) <= 600
    assert "已截断" in out


def test_compress_messages_keeps_recent():
    msgs = [{"role": "user", "content": "q" + str(i) * 50} for i in range(20)]
    out = compress_messages(msgs, budget_tokens=200)
    assert len(out) < len(msgs)
    assert out[-1]["content"] == msgs[-1]["content"]


def test_semantic_cache_exact_hit():
    c = SemanticCache(capacity=8, threshold=0.9)
    calls = {"n": 0}

    def fn(x):
        calls["n"] += 1
        return x * 2

    assert cache_call(fn, "key1", cache=c, x=3) == 6
    assert cache_call(fn, "key1", cache=c, x=3) == 6  # 命中，不重复执行
    assert calls["n"] == 1
    assert c.stats()["hits"] == 1


def test_caching_llm_factory_hit():
    settings.semantic_cache_enabled = True
    from src.core.llm.factory import get_llm
    from src.core.llm.cache import CachingLLM
    from src.core.llm.mock import MockLLM

    llm = get_llm()
    assert isinstance(llm, CachingLLM)
    assert isinstance(llm.inner, MockLLM)
    from src.services.semantic_cache import default_cache

    default_cache.clear()
    llm.chat("sys", "同一个问题", task="t")
    llm.chat("sys", "同一个问题", task="t")
    assert default_cache.stats()["hits"] >= 1
    settings.semantic_cache_enabled = False


def test_token_budget_guard():
    b = TokenBudget(budget=10)
    b.add_text("短文本")
    try:
        b.add_text("这是一段明显超过十token预算的较长中文文本用于触发异常")
        assert False, "应抛出 BudgetExceeded"
    except BudgetExceeded:
        pass


def test_max_iterations_guard():
    enforce_max_iterations(3, 8)
    try:
        enforce_max_iterations(9, 8)
        assert False, "应抛出 IterationLimitExceeded"
    except IterationLimitExceeded:
        pass


def test_token_optimize_api():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    from src.services import rbac

    tok = rbac.login("admin", "admin")
    r = client.get("/api/v1/analytics/token-optimize", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert "semantic_cache_enabled" in r.json()
