"""P9-C/D 验证：合规与风控增强（规则管理/发布闸门/审计/防爆破） + 数据可视化与运营（看板/导出/聚合）。

默认 Mock 模式，零 API Key。require_auth 在用例内开启，使用 admin 令牌。
"""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from src.core.config import settings
from src.core.db.engine import init_db, SessionLocal
from src.core.db.models import DistributionTask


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


# ---------------- P9-C2：租户级合规规则管理 ----------------
def test_compliance_rules_crud_and_block():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    c = client.post("/api/v1/compliance/rules",
                    json={"name": "测试拦截词", "rtype": "word", "pattern": "违禁词XYZ",
                          "level": "high", "action": "block"}, headers=h)
    assert c.status_code == 200
    rid = c.json()["rule_id"]
    assert rid > 0
    lst = client.get("/api/v1/compliance/rules?merchant_id=1", headers=h)
    assert any(x["id"] == rid for x in lst.json()["rules"])
    # 命中该规则 → 发布前闸门应拦截
    pc = client.post("/api/v1/compliance/precheck", json={"platform": "", "text": "含有违禁词XYZ"}, headers=h)
    assert pc.status_code == 200 and pc.json()["blocked"] is True
    assert client.delete(f"/api/v1/compliance/rules/{rid}", headers=h).json()["ok"] is True


def test_precheck_blocks_platform_word():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/v1/compliance/precheck",
                    json={"platform": "抖音", "text": "快来加微信领福利"}, headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["blocked"] is True and body["platform_hits"]


# ---------------- P9-C1：发布前合规闸门（集成到分发） ----------------
def test_publish_gate_blocks_violation():
    from src.services.publish_schedule import enqueue
    from src.core.db.models import Merchant

    init_db()
    with SessionLocal() as s:
        if not s.get(Merchant, 1):
            s.add(Merchant(id=1, name="P9CD测试商家"))
            s.commit()
    tid = enqueue("快来加微信领福利", "抖音", merchant_id=1)
    assert tid > 0
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/v1/distribution/process?merchant_id=1", headers=h)
    assert r.status_code == 200
    with SessionLocal() as s:
        t = s.get(DistributionTask, tid)
        assert t.status == "failed"
        assert "合规闸门" in t.error


# ---------------- P9-C3：操作审计日志 ----------------
def test_audit_log_records_login():
    client = _client()
    lr = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin"})
    assert lr.status_code == 200 and lr.json().get("token")
    h = {"Authorization": f"Bearer {lr.json()['token']}"}
    logs = client.get("/api/v1/audit/logs?action=login_success", headers=h)
    assert logs.status_code == 200
    assert any(l["action"] == "login_success" for l in logs.json()["logs"])


# ---------------- P9-C4：暴力破解防护 ----------------
def test_bruteforce_lockout_returns_423():
    client = _client()
    user = f"locktest_{int(time.time())}"
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"username": user, "password": "wrong"})
        assert r.status_code == 401
    r6 = client.post("/api/v1/auth/login", json={"username": user, "password": "wrong"})
    assert r6.status_code == 423


# ---------------- P9-D1：运营看板聚合 ----------------
def test_ops_dashboard_structure():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    r = client.get("/api/v1/ops/dashboard?merchant_id=1", headers=h)
    assert r.status_code == 200
    d = r.json()
    assert "funnel" in d and "trend" in d and "channel_breakdown" in d
    assert isinstance(d["funnel"], list) and isinstance(d["trend"]["days"], list)


# ---------------- P9-D2：运营报表导出 ----------------
def test_ops_export_csv():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    r = client.get("/api/v1/ops/export?merchant_id=1", headers=h)
    assert r.status_code == 200
    assert "day,exposure" in r.text


# ---------------- P9-D3：调度指标聚合 ----------------
def test_scheduler_aggregate_metrics():
    from src.core.scheduler import _aggregate_metrics

    n = _aggregate_metrics()
    assert isinstance(n, int) and n >= 0


# ---------------- P9-D4：前端运营看板页 ----------------
def test_ops_dashboard_page_renders():
    client = _client()
    r = client.get("/ops-dashboard")
    assert r.status_code == 200 and "echarts.min.js" in r.text
