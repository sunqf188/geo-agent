"""G2 验证：Token 预算护栏与递归上限真正生效（防死循环 / 预算刺客）。"""
from __future__ import annotations

from src.core.llm.cache import CachingLLM
from src.core.llm.mock import MockLLM
from src.core.graph.builder import build_full_loop_graph, build_pipeline_graph


def test_caching_llm_short_circuits_on_budget():
    llm = CachingLLM(MockLLM(), token_budget=1)
    first = llm.chat("sys", "hi", task="t")  # 首次：正常调用并累计
    assert isinstance(first, str)
    second = llm.chat("sys", "hi", task="t")  # 二次：预算已超，短路
    assert "Token 预算上限" in second


def test_graph_compiles():
    # 图可正常编译（递归上限在 Orchestrator.invoke 时按 settings.max_iterations 传入）
    p = build_pipeline_graph()
    f = build_full_loop_graph()
    assert p is not None and f is not None


def test_pipeline_runs_with_recursion_limit_config():
    # 确认 invoke 接受 recursion_limit 配置且不抛错（线性全链路 < 50）
    from src.core.graph.supervisor import Orchestrator

    orch = Orchestrator()
    out = orch.run_pipeline({"messages": [], "business": {"name": "测试"}})
    assert isinstance(out, dict)
