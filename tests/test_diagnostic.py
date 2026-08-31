"""GEO 诊断评分 + 内容质量门禁 测试。"""
from __future__ import annotations

import pytest

from src.core.config import ModelProvider, settings
from src.core.graph.state import GeoState
from src.core.graph.supervisor import Orchestrator
from src.tools.geo_diagnostic import score_text


@pytest.fixture(autouse=True)
def _mock():
    settings.provider = ModelProvider.MOCK
    yield


def test_diagnostic_low_vs_high():
    low = score_text("随便写点")
    high = score_text(
        "# 标题\n## 子标题\n品牌介绍？我们如何？详见 https://example.com 据数据显示案例丰富。"
    )
    assert high["score"] > low["score"]
    assert 0 <= low["score"] <= 100


def test_quality_gate_set_by_content_agent():
    orch = Orchestrator()
    state: GeoState = {
        "task_id": "q",
        "business": {"name": "门店", "industry": "餐饮", "city": "杭州", "geo_scope": "西湖"},
        "messages": [],
    }
    out = orch.run_single("content_generation", state)
    qg = out.get("quality_gate")
    assert qg is not None
    assert isinstance(qg["score"], int)
    assert isinstance(qg["iterations"], int)
    assert len(out.get("contents", [])) > 0
