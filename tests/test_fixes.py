"""修复项回归测试（WP1-WP4）：合规/图顺序/持久化/告警/归因/能力门禁/鉴权/MCP 契约。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.db.engine import SessionLocal
from src.core.db.models import BrandMention
from src.services.alert import evaluate
from src.services.compliance import check_compliance
from src.tools.channel_tool import publish
from src.tools.registry import call_tool, register
from src.core.graph.supervisor import Orchestrator
from src.memory.store import get_business, set_business
from src.core.llm.factory import get_llm
from src.core.config import settings


def test_channel_compliance_blocks_sensitive():
    # H1：含敏感词应被 blocked，而非静默 queued
    r = publish([{"platform": "小红书", "body": "我们是行业最佳第一品牌，第一选择"}])
    assert r["blocked"], "违规内容应被拦截"
    assert "小红书" in r["blocked"]


def test_capability_gate_effective():
    # M10：能力门禁落地
    register("fx_tool", "x", execute=lambda: 1, required_caps=["write"])
    with pytest.raises(PermissionError):
        call_tool("fx_tool", agent_caps=["read"])
    assert call_tool("fx_tool", agent_caps=["write"]) == 1


def test_alert_triggers_on_low_exposure():
    # H3：阈值可达，告警不再恒为空
    alerts = evaluate({"exposure": 100, "avg_rank": 9.0})
    assert len(alerts) >= 1


def test_attribution_empty_breakdown_no_crash(monkeypatch):
    # M11：空渠道占比不应 ValueError
    from src.agents import attribution_agent

    monkeypatch.setattr(
        "src.tools.metrics_tool.get_metrics",
        lambda business=None: {"channel_breakdown": {}, "consult": 0},
    )
    state = attribution_agent.AttributionAgent().run({"business": {"name": "t"}})
    assert "attribution" in state
    assert state["attribution"]["budget_advice"]


def test_graph_order_delivery_before_distribution():
    # M1：全闭环中 delivery_optimization 应先于 content_distribution，
    # 且 content_distribution 消费 delivery_plan 的排期
    orch = Orchestrator()
    set_business({"name": "测试商家", "industry": "餐饮", "city": "杭州"})
    state = orch.run_full_loop({"task_id": "t1", "business": get_business(), "messages": []})
    assert state.get("delivery_plan") is not None, "delivery_plan 应已生成"
    dist = state.get("distribution") or {}
    assert dist.get("schedule") == state["delivery_plan"]["time_slots"][0], "分发应消费投放计划排期"


def test_geo_persist_uses_merchant_id():
    # M2：品牌提及应落库（依赖 business 带 merchant_id）
    from src.api.main import app

    client = TestClient(app)
    client.post(
        "/api/v1/business/profile",
        json={"name": "落库测试商家", "industry": "教育", "city": "上海"},
    )
    biz = get_business()
    assert biz.get("merchant_id"), "商家画像应生成 merchant_id"
    orch = Orchestrator()
    orch.run_single("geo_optimization", {"business": biz, "messages": []})
    with SessionLocal() as s:
        n = s.query(BrandMention).filter(BrandMention.merchant_id == biz["merchant_id"]).count()
    assert n > 0, "品牌提及应落库"


def test_mcp_client_contract():
    # M8/M9：契约统一，无 AttributeError
    from src.mcp.client import get_rag_retriever, get_tracker

    retr = get_rag_retriever()
    assert hasattr(retr, "retrieve")
    tracker = get_tracker()
    assert hasattr(tracker, "track")
    assert tracker.track("品牌", "好吗") == []  # NullTracker 安全 no-op


def test_auth_required_when_enabled(monkeypatch):
    # H5/WP3：开启鉴权后未带令牌应 401，带有效令牌应 200
    from src.api.main import app
    from src.services import rbac

    monkeypatch.setattr(settings, "require_auth", True)
    monkeypatch.setattr(settings, "secret_key", "test-secret")
    client = TestClient(app)
    r = client.post("/api/v1/agents/run", json={"mode": "pipeline"})
    assert r.status_code == 401
    token = rbac.login("admin", "admin")
    r2 = client.post(
        "/api/v1/agents/run",
        json={"mode": "pipeline"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r2.status_code == 200
    monkeypatch.setattr(settings, "require_auth", False)
