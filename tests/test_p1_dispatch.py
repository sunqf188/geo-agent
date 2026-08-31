"""P1 指令调度 + 6 模块子 Agent 测试。默认 Mock 模式，零 API Key。"""
from __future__ import annotations

import pytest

from src.core.config import ModelProvider, settings
from src.core.dispatch import get_hub
from src.memory.store import set_business


@pytest.fixture(autouse=True)
def _force_mock():
    settings.provider = ModelProvider.MOCK
    set_business({
        "name": "杭州XX门店", "industry": "本地生活",
        "city": "杭州", "geo_scope": "西湖区", "merchant_id": 1,
    })
    yield


def test_six_module_agents_registered():
    hub = get_hub()
    for m in (
        "knowledge_asset", "insight_strategy", "content_production",
        "distribution", "monitoring", "optimization",
        "compliance", "system_admin", "crm", "location_marketing",
        "business_conversion",
    ):
        assert m in hub.modules, f"缺失模块: {m}"
    assert len(hub.modules) == 11


def test_submit_and_execute_instruction():
    hub = get_hub()
    t = hub.submit(module="knowledge_asset", action="import_brand_assets",
                   payload={"url": "https://example.com"}, user="tester", priority=1)
    assert t["status"] == "pending"
    res = hub.process_task(t["task_id"])
    assert res["status"] == "done", res.get("error")
    assert res["module"] == "knowledge_asset"
    assert "geo_optimization" in res["result"]["result"]


def test_module_console_templates():
    hub = get_hub()
    tpl = hub.module_templates()
    assert len(tpl) == 11
    names = {m["key"] for m in tpl}
    assert "content_production" in names
    # 每个模块至少暴露一个可执行的指令动作
    assert all(len(m["actions"]) >= 1 for m in tpl)


def test_run_module_directly():
    hub = get_hub()
    out = hub.run_module("insight_strategy", {"action": "mine_questions"})
    assert out["module"] == "insight_strategy"
    assert "keyword_mining" in out["result"]


def test_priority_queue_consumed():
    hub = get_hub()
    hub.submit(module="distribution", action="publish_media", priority=1)
    hub.submit(module="distribution", action="generate_city_substation", priority=0)
    res = hub.process_next(module="distribution", limit=10)
    assert res["processed"] >= 2


def test_orchestrator_run_module():
    from src.core.graph.supervisor import Orchestrator

    orch = Orchestrator()
    out = orch.run_module("monitoring", {"action": "report"})
    assert out["module"] == "monitoring"
    assert "attribution" in out["result"]
