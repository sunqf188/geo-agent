"""工具注册表 + 能力门禁 测试。"""
from __future__ import annotations

from src.tools.registry import call_tool, get_tool, list_tools, register


def test_register_and_call():
    register("demo", "demo tool", execute=lambda x: x * 2, required_caps=["write"])
    assert "demo" in list_tools()
    assert call_tool("demo", agent_caps=["write"], x=3) == 6


def test_capability_gate_blocks():
    register("demo2", "needs bash", execute=lambda: 1, required_caps=["bash"])
    import pytest

    with pytest.raises(PermissionError):
        call_tool("demo2", agent_caps=["read"])


def test_builtin_tools_registered():
    from src.core.graph.supervisor import Orchestrator

    Orchestrator()  # 触发 register_builtin_tools
    for name in ("ai_search_query", "content_publish", "geo_analyze", "multimodal_generate", "geo_diagnostic"):
        assert name in list_tools(), f"缺失内置工具: {name}"
        assert get_tool(name).required_caps  # 已声明能力
