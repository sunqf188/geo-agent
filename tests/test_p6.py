"""P6 全域营销闭环测试（N1-N12 + N7 + N9）。默认 Mock 模式。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import ModelProvider, settings


@pytest.fixture(autouse=True)
def _mock():
    settings.provider = ModelProvider.MOCK
    yield


# ---------- N9 RAG 商家隔离 ----------
def test_n9_vectorstore_merchant_isolation():
    import time
    from src.core.rag.vectorstore import VectorStore

    # 使用唯一 merchant_id 避免 chroma 持久化目录累积影响隔离判定
    uid = int(time.time()) % 100000 + 1000
    a = VectorStore(collection="geo_kb", merchant_id=uid)
    b = VectorStore(collection="geo_kb", merchant_id=uid + 1)
    a.add_documents([{"text": "商家A专属知识", "metadata": {"src": "a"}}])
    b.add_documents([{"text": "商家B专属知识", "metadata": {"src": "b"}}])
    res_a = a.search("知识")
    res_b = b.search("知识")
    assert all("商家A" in r["text"] for r in res_a), "A 检索混入了 B 的内容"
    assert all("商家B" in r["text"] for r in res_b), "B 检索混入了 A 的内容"
    assert not any("商家B" in r["text"] for r in res_a)
    assert not any("商家A" in r["text"] for r in res_b)


# ---------- N1 线索 CRM 服务 ----------
def test_n1_crm_collect_list_remind():
    from src.services.crm import collect_lead, list_leads, due_reminders

    lid = collect_lead(1, "抖音", "13800000000", "high")
    assert lid
    leads = list_leads(1)
    assert any(l["id"] == lid for l in leads)
    # 到期提醒不报错（无 follow_at 时为空）
    assert isinstance(due_reminders(1), list)


# ---------- N3 问答库 ----------
def test_n3_faq_lib():
    from src.services.faq_lib import import_faq, list_faq, inc_cite

    n = import_faq(1, [{"q": "营业时间？", "a": "9-21点"}])
    assert n == 1
    faq = list_faq(1)
    assert any(f["question"] == "营业时间？" for f in faq)
    inc_cite("营业时间？")
    faq2 = list_faq(1)
    row = next(f for f in faq2 if f["question"] == "营业时间？")
    assert row["cite_count"] >= 1


# ---------- N4 竞品差异化 ----------
def test_n4_competitor_diff():
    from src.services.competitor_diff import differentiate

    d = differentiate("装修", ["竞品X"], our_selling="本地化案例")
    assert d["competitors"] == ["竞品X"]
    assert "差异化" in d["differentiation"]


# ---------- N6 导出（缺 openpyxl 回退 CSV） ----------
def test_n6_export_fallback_csv():
    from src.services.export import export_rows

    out = export_rows([{"a": 1, "b": 2}, {"a": 3, "b": 4}], "k")
    assert out["format"] in ("xlsx", "csv")
    assert "k." in out["filename"]


# ---------- N8 子账号配额 ----------
def test_n8_subaccount():
    from src.services.subaccount import create_subaccount, enforce_quota

    uid = create_subaccount(1, "op1", "operator", 100)
    assert uid
    assert enforce_quota(uid, 1)["ok"] is True
    assert enforce_quota(99999, 1)["ok"] is False


# ---------- N10 计费失败不扣费 + 月重置 ----------
def test_n10_billing_fail_no_charge():
    from src.core.db.engine import SessionLocal
    from src.core.db.models import Merchant
    from src.services.billing import reset_monthly_quota, charge, get_quota

    with SessionLocal() as s:
        m = Merchant(name="P6计费测试商家", industry="测试", city="杭州", geo_scope="", tenant_id=None)
        s.add(m)
        s.commit()
        mid = m.id
    reset_monthly_quota(mid, 10)
    before = get_quota(merchant_id=mid)["used"]
    # 失败不计费
    c = charge(mid, cost=1, ok=False)
    assert c["charged"] is False
    assert get_quota(merchant_id=mid)["used"] == before
    # 成功计费
    c2 = charge(mid, cost=1, ok=True)
    assert c2["charged"] is True
    assert get_quota(merchant_id=mid)["used"] == before + 1


# ---------- N11 OEM 客服 ----------
def test_n11_oem_support():
    from src.services import branding

    branding.ensure_tenant("代理A", "agent-a", 0.3, "代理市")
    tid = branding.ensure_tenant("代理A", "agent-a", 0.3, "代理市")
    branding.set_support(tid, {"brand": "代理A-GEO", "support_contact": "wx:agent-a"})
    sup = branding.get_support(tid)
    assert sup["brand"] == "代理A-GEO"
    assert sup["support_contact"] == "wx:agent-a"


# ---------- N12 PII 加密 + 脱敏 ----------
def test_n12_pii_crypto():
    from src.services.crypto import encrypt_pii, decrypt_pii, mask_pii

    t = encrypt_pii("13812345678")
    assert t != "13812345678"
    assert decrypt_pii(t) == "13812345678"
    assert mask_pii("13812345678") == "138****5678"
    assert "***" in mask_pii("a@b.com")


# ---------- N5 内容格式（短视频脚本结构化） ----------
def test_n5_content_format():
    from src.agents.content_generation_agent import ContentGenerationAgent

    agent = ContentGenerationAgent()
    state = {
        "business": {"name": "X店", "industry": "餐饮", "city": "杭州", "merchant_id": 1},
        "keywords": [{"term": "杭州火锅"}], "format": "短视频脚本",
    }
    out = agent.run(state)
    assert out["generated_format"] == "短视频脚本"
    assert out["contents"]


# ---------- N7 前端 + 接口（需鉴权） ----------
def _client_token():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    client = TestClient(__import__("src.api.main", fromlist=["app"]).app)
    from src.services import rbac

    tok = rbac.login("admin", "admin")
    return client, tok


def test_n7_analytics_endpoints():
    client, tok = _client_token()
    h = {"Authorization": f"Bearer {tok}"}
    r1 = client.get("/api/v1/analytics/region-matrix?merchant_id=1", headers=h)
    assert r1.status_code == 200 and r1.json()["cities"]
    r2 = client.get("/api/v1/analytics/heatmap?merchant_id=1", headers=h)
    assert r2.status_code == 200 and r2.json()["matrix"]
    r3 = client.get("/map")
    r4 = client.get("/heatmap")
    r5 = client.get("/crm")
    assert r3.status_code == 200 and r4.status_code == 200 and r5.status_code == 200
    settings.require_auth = False


def test_n2_publish_account_bind():
    client, tok = _client_token()
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/v1/publish/account/bind", json={"merchant_id": 1, "platform": "抖音", "account": "x"}, headers=h)
    assert r.status_code == 200 and r.json()["ok"] is True
    settings.require_auth = False


def test_n1_leads_api():
    client, tok = _client_token()
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/v1/leads/collect", json={"merchant_id": 1, "contact": "13900000000", "intent_level": "mid"}, headers=h)
    assert r.status_code == 200 and r.json()["lead_id"]
    lst = client.get("/api/v1/leads/list?merchant_id=1", headers=h)
    assert lst.status_code == 200 and "leads" in lst.json()
    settings.require_auth = False
