"""P9-A 验证：SaaS 基座加固（租户隔离 / 限流 / OEM 贴牌 / 分账结算 / 通知 / ECharts）。

默认 Mock 模式，零 API Key。测试期间限流已在 conftest 关闭，限流逻辑由单独用例启用验证。
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import settings
from src.core.db.engine import init_db
from src.core.ratelimit import limiter
from src.api.routes.deps import dashboard_scope, campaign_scope
from src.services import branding as brand_svc
from src.integrations import notify as notify_adapters


def _client():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    app = __import__("src.api.main", fromlist=["app"]).app
    return TestClient(app)


def _admin_token(client):
    from src.services import rbac

    return rbac.login("admin", "admin")


@pytest.fixture(autouse=True)
def _restore_settings():
    ra, rl, sk = settings.require_auth, settings.rate_limit_enabled, settings.secret_key
    yield
    settings.require_auth, settings.rate_limit_enabled, settings.secret_key = ra, rl, sk


# ---------------- P9-A1：租户数据隔离 ----------------
def test_scope_helper_super_may_pass_merchant_id():
    from src.services.rbac import ROLE_SUPER

    super_user = {"tenant_id": None, "role": ROLE_SUPER, "merchant_id": None}
    assert dashboard_scope(1, super_user) == 1
    assert campaign_scope(2, super_user) == 2


def test_scope_helper_merchant_cannot_cross():
    from src.services.rbac import ROLE_AGENT, ROLE_MERCHANT

    # 商家越权 override 被忽略，强制返回自身商家，杜绝越权读取他人数据
    merchant = {"tenant_id": 5, "role": ROLE_MERCHANT, "merchant_id": 5}
    assert dashboard_scope(2, merchant) == 5
    assert campaign_scope(9, merchant) == 5
    # 代理商/运营可经 override 预览指定商家
    agent = {"tenant_id": 5, "role": ROLE_AGENT, "merchant_id": None}
    assert dashboard_scope(3, agent) == 3


def test_analytics_super_can_pass_merchant_id():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    r = client.get("/api/v1/analytics/dashboard?merchant_id=1", headers=h)
    assert r.status_code == 200 and r.json()["summary"]


# ---------------- P9-A2：限流 429 ----------------
def test_ratelimit_returns_429_when_enabled():
    settings.require_auth = True
    settings.rate_limit_enabled = True
    limiter.max_calls = 50  # 收窄便于快速触发（内存令牌桶）
    limiter._hits.clear()
    app = __import__("src.api.main", fromlist=["app"]).app
    with TestClient(app) as c:
        got_429 = False
        for _ in range(80):
            r = c.get("/api/v1/branding/by-host", headers={"host": "x.example.com"})
            if r.status_code == 429:
                got_429 = True
                break
    assert got_429


# ---------------- P9-A3：OEM 贴牌按域名解析 ----------------
def test_branding_by_host_resolves_tenant():
    init_db()
    tid = brand_svc.ensure_tenant("ACME代理", "acme")
    brand_svc.set_branding(tid, {"brand_name": "ACME牌", "logo": "http://x/logo.png"})
    client = _client()
    r = client.get("/api/v1/branding/by-host", headers={"host": "acme.example.com"})
    assert r.status_code == 200
    b = r.json()["branding"]
    assert b.get("brand_name") == "ACME牌"


# ---------------- P9-A4：分账结算（提现 / 发票） ----------------
def test_withdraw_and_invoice_flow():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    w = client.post("/api/v1/billing/withdraw", json={"tenant_id": 1, "amount": 1200.0}, headers=h)
    assert w.status_code == 200 and "withdraw_id" in w.json()
    wid = w.json()["withdraw_id"]
    ap = client.post(f"/api/v1/billing/withdraw/{wid}/approve", json={"approver": "fin", "ok": True}, headers=h)
    assert ap.status_code == 200 and ap.json()["status"] == "paid"
    inv = client.post("/api/v1/billing/invoice", json={"tenant_id": 1, "title": "ACME科技", "tax_no": "9133", "amount": 1200.0}, headers=h)
    assert inv.status_code == 200 and "invoice_id" in inv.json()
    ls = client.get("/api/v1/billing/invoices?tenant_id=1", headers=h)
    assert ls.status_code == 200 and ls.json()["invoices"]


# ---------------- P9-A5：通知短信/企微降级 ----------------
def test_notify_sms_degrades_without_key(monkeypatch):
    monkeypatch.delenv("SMS_API_KEY", raising=False)
    res = notify_adapters.send_sms("13800000000", "验证码")
    assert res["delivered"] is False and res["degraded"] is True

    monkeypatch.delenv("WECOM_WEBHOOK", raising=False)
    res2 = notify_adapters.send_wecom("", "告警")
    assert res2["delivered"] is False and res2["degraded"] is True


def test_notify_sms_endpoint_accepts():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/v1/notify/sms", json={"recipient": "13800000000", "content": "hi"}, headers=h)
    assert r.status_code == 200 and "notification_id" in r.json()


# ---------------- P9-A6：ECharts 挂载 ----------------
def test_echarts_mounted_on_dashboards():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    app = __import__("src.api.main", fromlist=["app"]).app
    with TestClient(app) as c:
        tok = _admin_token(c)
        h = {"Authorization": f"Bearer {tok}"}
        for path in ("/dashboard", "/heatmap", "/map"):
            if path.startswith("/api"):
                rr = c.get(path, headers=h)
            else:
                rr = c.get(path)
            assert rr.status_code == 200
            assert "echarts.min.js" in rr.text
