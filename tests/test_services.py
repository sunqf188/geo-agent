"""M1 中台 / M7 商业赋能 服务单测（SQLite 内存态文件）。"""
from __future__ import annotations

import pytest

from src.core.db.engine import init_db
from src.services import agency, billing, branding, compliance, rbac


@pytest.fixture(autouse=True)
def _db():
    init_db()
    yield


def test_compliance_blocks_sensitive():
    r = compliance.check_compliance("我们是行业最佳第一品牌")
    assert not r["ok"]
    assert "最佳" in r["issues"]


def test_rbac_permission():
    assert rbac.has_permission("merchant", "campaign:run")
    assert not rbac.has_permission("merchant", "tenant:manage")
    # 新签名：login(username, password, role?)；先注册再以口令登录
    rbac.register_user("alice", "secret123", rbac.ROLE_AGENT)
    tok = rbac.login("alice", "secret123", role=rbac.ROLE_AGENT)
    payload = rbac.verify_token(tok)
    assert payload["r"] == "agent"
    # 错误口令应失败
    import pytest

    with pytest.raises(ValueError):
        rbac.login("alice", "wrong")
    # 伪造令牌无法通过校验
    with pytest.raises(ValueError):
        rbac.verify_token("Zm9v.bar")


def test_billing_commission_split():
    tid = branding.ensure_tenant("代理A", "agent-a", commission_rate=0.3)
    mid = agency.create_merchant(tid, "商家B", "餐饮", "杭州")
    res = billing.create_package("专业版", 1000.0)
    order = billing.create_order(mid, res, custom_price=1000.0)
    assert order["commission_amount"] == 300.0
    assert order["merchant_settle"] == 700.0


def test_region_protection():
    tid1 = branding.ensure_tenant("代理X", "agent-x", region_city="杭州")
    tid2 = branding.ensure_tenant("代理Y", "agent-y", region_city="")
    assert agency.region_allowed(tid1, "杭州") is True   # 自有城市可开通
    assert agency.region_allowed(tid2, "杭州") is False  # 已被 tid1 独占
    assert agency.region_allowed(tid2, "宁波") is True   # 未独占城市可开通
