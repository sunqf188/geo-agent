"""M2/M3 联调冒烟：模块走通 LLM 并记录用量；7 个 Agent 接入模型。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import ModelProvider, settings
from src.core.dispatch import get_hub
from src.core.llm.usage import totals
from src.services import rbac


@pytest.fixture(autouse=True)
def _mock():
    settings.provider = ModelProvider.MOCK
    yield


def _client():
    return TestClient(__import__("src.api.main", fromlist=["app"]).app)


def test_module_runs_and_records_usage():
    rbac.seed_default_admin()
    hub = get_hub()
    t = hub.submit(module="optimization", action="optimize", user="tester", priority=1)
    res = hub.process_task(t["task_id"])
    assert res["status"] == "done"
    assert len(totals()) >= 1
    r = _client().get("/api/v1/model-profiles/stats")
    assert r.status_code == 200
    assert isinstance(r.json(), list) and len(r.json()) >= 1


def test_all_six_modules_end_to_end():
    hub = get_hub()
    templates = {m["key"]: m["actions"] for m in hub.module_templates()}
    for m in ("knowledge_asset", "insight_strategy", "content_production", "distribution", "monitoring", "optimization"):
        action = (templates.get(m) or ["run"])[0]
        t = hub.submit(module=m, action=action, user="tester", priority=1)
        res = hub.process_task(t["task_id"])
        assert res["status"] == "done", f"{m} failed: {res}"
