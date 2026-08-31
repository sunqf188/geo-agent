"""端到端流水线测试：默认 Mock 模式下无需任何 API Key 即可跑通 5 个 Agent。"""
from __future__ import annotations

import pytest

from src.core.config import ModelProvider, settings
from src.core.graph.state import GeoState
from src.core.graph.supervisor import Orchestrator


@pytest.fixture(autouse=True)
def _force_mock():
    settings.provider = ModelProvider.MOCK
    yield


def _base_state() -> GeoState:
    return {
        "task_id": "test",
        "business": {
            "name": "测试门店",
            "industry": "本地生活",
            "city": "杭州",
            "geo_scope": "西湖区",
            "description": "一家提供到店体验的门店",
        },
        "messages": [],
    }


def test_pipeline_runs_end_to_end():
    orch = Orchestrator()
    state = orch.run_pipeline(_base_state())
    assert len(state.get("keywords", "")) > 0, "应产出关键词"
    assert len(state.get("contents", "")) > 0, "应产出内容"
    assert state.get("delivery_plan") is not None, "应生成投放方案"
    assert len(state.get("leads", "")) > 0, "应产生线索"
    assert state.get("report") is not None, "应生成复盘报告"
    assert state.get("error", "") == "", f"不应有错误: {state.get('error')}"


def test_single_agent_routing():
    orch = Orchestrator()
    state = orch.run_single("keyword_mining", _base_state())
    assert state["current_agent"] == "keyword_mining"
    assert len(state["keywords"]) > 0


def test_unknown_agent_raises():
    orch = Orchestrator()
    with pytest.raises(KeyError):
        orch.run_single("not_exist", _base_state())
