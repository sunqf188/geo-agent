"""P7 全域营销闭环增强测试（A/B/C/D/E/F 六阶段）。默认 Mock 模式。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import ModelProvider, settings


@pytest.fixture(autouse=True)
def _mock():
    settings.provider = ModelProvider.MOCK
    yield


def _client_token():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    client = TestClient(__import__("src.api.main", fromlist=["app"]).app)
    from src.services import rbac

    return client, rbac.login("admin", "admin")


# ---------- P7-C 地理位置营销 第10子Agent ----------
def test_p7c_location_marketing():
    from src.core.dispatch import get_hub
    from src.memory.store import set_business

    set_business({"name": "X", "industry": "餐饮", "city": "上海", "geo_scope": "浦东", "merchant_id": 1})
    hub = get_hub()
    assert "location_marketing" in hub.modules
    out = hub.run_module("location_marketing", {"action": "analyze_district"})
    assert out["result"]["resident_population"] > 0
    camp = hub.run_module("location_marketing", {"action": "plan_region_campaign",
                                                 "payload": {"name": "浦东", "priority": "high"}})
    assert camp["result"]["id"]


# ---------- P7-B llms.txt + 优化方案推荐 ----------
def test_p7b_llms_and_recommend():
    from src.core.dispatch import get_hub
    from src.memory.store import set_business

    set_business({"name": "X", "industry": "装修", "city": "杭州", "merchant_id": 1})
    hub = get_hub()
    r1 = hub.run_module("optimization", {"action": "generate_llms_txt", "payload": {"site_url": "https://x.com"}})
    assert "llms.txt" in r1["result"]["content"]
    r2 = hub.run_module("optimization", {"action": "recommend_plan"})
    assert "plans" in r2["result"] and r2["result"]["plans"]


# ---------- P7-A 发布排期闭环 ----------
def test_p7a_publish_schedule():
    from src.core.db.engine import SessionLocal
    from src.core.db.models import Merchant
    from src.services.publish_schedule import enqueue, list_queue, process_queue, retry

    with SessionLocal() as s:
        m = Merchant(name="P7发布测试商家", industry="测试", city="杭州", geo_scope="", tenant_id=None)
        s.add(m)
        s.commit()
        mid = m.id
    tid = enqueue("测试内容", "抖音", mid)
    assert tid
    q = list_queue(mid)
    assert any(t["id"] == tid for t in q)
    res = process_queue(mid)
    assert "published" in res
    # 失败重试
    retry(tid)


# ---------- P7-D 套餐约束 ----------
def test_p7d_package_limits():
    from src.core.db.engine import SessionLocal
    from src.core.db.models import Merchant
    from src.services.package_limits import get_limits
    from src.services.subaccount import create_subaccount

    with SessionLocal() as s:
        m = Merchant(name="P7套餐测试商家", industry="测试", city="杭州", geo_scope="", tenant_id=None)
        s.add(m)
        s.commit()
        mid = m.id
    lim = get_limits(mid)
    # 基础版子账号上限 3，先造满
    for i in range(lim["subaccount"]):
        create_subaccount(mid, f"sub_{i}_{id(i)}")
    extra = create_subaccount(mid, f"sub_over_{id(lim)}")
    assert extra == -1  # 超过上限


# ---------- P7-E CRM 增强 ----------
def test_p7e_crm_enhance():
    from src.core.db.engine import SessionLocal
    from src.core.db.models import Merchant
    from src.services.crm import collect_lead, auto_assign, add_follow, escalate, record_private_domain, private_domain_report

    with SessionLocal() as s:
        m = Merchant(name="P7CRM测试商家", industry="测试", city="杭州", geo_scope="", tenant_id=None)
        s.add(m)
        s.commit()
        mid = m.id
    lid = collect_lead(mid, "抖音", "13700000000", "high")
    assert lid
    ra = auto_assign(mid, "round_robin")
    assert "assigned" in ra
    assert add_follow(lid, method="phone", content="已沟通", stage="following")
    assert isinstance(escalate(mid, 7), list)
    record_private_domain(mid, "抖音", clicks=100, adds=20, conversions=5)
    rep = private_domain_report(mid)
    assert rep["clicks"] == 100 and rep["rate"] == 0.2


# ---------- P7-E FAQ 分类 + 导入 ----------
def test_p7e_faq_category():
    from src.services.faq_lib import import_faq, list_faq

    import_faq(5, [{"q": "价格？", "a": "299", "category": "价格询问"}])
    faq = list_faq(5, category="价格询问")
    assert any(f["category"] == "价格询问" for f in faq)


# ---------- P7-F 合规平台 + 抄袭 ----------
def test_p7f_compliance_platform():
    from src.services.compliance import platform_check

    r = platform_check("小红书", "加微信私聊")
    assert r["platform_hits"]
    r2 = platform_check("抖音", "正常内容无违规")
    assert not r2["platform_hits"]


# ---------- P7-F 关键词报表导出 ----------
def test_p7f_keyword_export():
    from src.services.keyword_report import export_report

    out = export_report("上海装修公司", "装修", "上海", "浦东")
    assert out["total"] >= 0 and "file" in out


# ---------- P7-F 看板竞品/费用 ----------
def test_p7f_analytics():
    client, tok = _client_token()
    h = {"Authorization": f"Bearer {tok}"}
    r1 = client.get("/api/v1/analytics/competitor-compare?merchant_id=1&competitor=竞品X", headers=h)
    assert r1.status_code == 200 and r1.json()["compare"]
    r2 = client.get("/api/v1/analytics/cost?merchant_id=1", headers=h)
    assert r2.status_code == 200 and "cost_per_lead" in r2.json()
    r3 = client.get("/api/v1/analytics/keyword-export?seed=杭州装修", headers=h)
    assert r3.status_code == 200


# ---------- 前端页面 ----------
def test_p7_pages():
    client, tok = _client_token()
    for p in ("/geo-optimize", "/distribution", "/location", "/map", "/heatmap", "/crm"):
        assert client.get(p).status_code == 200
    settings.require_auth = False
