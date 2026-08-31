"""新增 Agent / 全闭环 / 中台服务 测试。默认 Mock 模式，零 API Key 运行。"""
from __future__ import annotations

import pytest

from src.core.config import ModelProvider, settings
from src.core.graph.state import GeoState
from src.core.graph.supervisor import Orchestrator


@pytest.fixture(autouse=True)
def _force_mock():
    settings.provider = ModelProvider.MOCK
    yield


def _state() -> GeoState:
    return {
        "task_id": "t",
        "business": {"name": "杭州XX门店", "industry": "本地生活", "city": "杭州", "geo_scope": "西湖区"},
        "messages": [],
    }


def test_all_13_agents_registered():
    orch = Orchestrator()
    agents = orch.list_agents()
    for expected in [
        "keyword_mining", "content_generation", "delivery_optimization",
        "customer_service", "effect_review", "multimodal_generation",
        "geo_optimization", "aeo_optimization", "geo_marketing",
        "content_distribution", "aio_interaction", "attribution", "agency_material",
    ]:
        assert expected in agents, f"缺失 Agent: {expected}"


def test_full_loop_runs():
    orch = Orchestrator()
    state = orch.run_full_loop(_state())
    assert state.get("error", "") == "", f"全闭环错误: {state.get('error')}"
    assert len(state.get("keywords", [])) > 0
    assert len(state.get("contents", [])) > 0
    assert state.get("geo_report") is not None
    assert state.get("aeo_report") is not None
    assert state.get("geo_marketing") is not None
    assert state.get("distribution") is not None
    assert state.get("aio_profile") is not None
    assert state.get("attribution") is not None
    assert state.get("agency_material") is not None
    assert state.get("report") is not None


def test_single_new_agent():
    orch = Orchestrator()
    state = _state()
    state = orch.run_single("content_generation", state)  # 先生成内容
    state = orch.run_single("multimodal_generation", state)
    assert state["current_agent"] == "multimodal_generation"
    assert len(state.get("media", [])) > 0
