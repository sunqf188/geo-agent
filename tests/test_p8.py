"""P8 验证：每 Agent 模型绑定生效 + 指令优先于自动化 + 管理/部署闭环。

默认 Mock 模式，零 API Key。避免跨测试污染：改动 ModelProfile 的用例在 finally 中清理掉。
"""
from __future__ import annotations

import pytest
from src.core.config import ModelProvider, settings
from src.core.dispatch import get_hub, get_worker, DispatchWorker
from src.core.llm.factory import get_llm, get_llm_for_module, _current_module
from src.core.llm.mock import MockLLM
from src.core.db.engine import SessionLocal, init_db
from src.core.db.models import ModelProfile as MP
from src.memory.store import set_business


@pytest.fixture(autouse=True)
def _force_mock():
    settings.provider = ModelProvider.MOCK
    set_business({
        "name": "杭州XX门店", "industry": "本地生活",
        "city": "杭州", "geo_scope": "西湖区", "merchant_id": 1,
    })
    yield


def _make_profile(module: str, **kw) -> MP:
    init_db()
    with SessionLocal() as s:
        s.query(MP).filter_by(module=module).delete()
        p = MP(module=module, provider=kw.get("provider", "mock"),
               model=kw.get("model", ""), tier=kw.get("tier", "large"),
               deploy_mode=kw.get("deploy_mode", "api"),
               base_url=kw.get("base_url", ""), api_key=kw.get("api_key", ""),
               auto_run=kw.get("auto_run", True), name=module)
        s.add(p)
        s.commit()
        return p


def _drop_profile(module: str) -> None:
    with SessionLocal() as s:
        s.query(MP).filter_by(module=module).delete()
        s.commit()


# ---------------- P8-A1：每 Agent 模型绑定真正生效 ----------------
def test_module_profile_consulted_via_contextvar():
    from src.mcp.client import MCPBackedLLM

    try:
        _make_profile("content_production", deploy_mode="mcp", tier="small")
        # 设置模块上下文后，模块内 get_llm() 应读取该模块画像（deploy_mode=mcp -> MCPBackedLLM）
        tok = _current_module.set("content_production")
        try:
            assert isinstance(get_llm(), MCPBackedLLM)
        finally:
            _current_module.reset(tok)
        # 显式 module_key 同样走模块画像
        assert isinstance(get_llm(module_key="content_production"), MCPBackedLLM)
        # 无上下文、无 module_key 时回退全局默认（mock）
        assert isinstance(get_llm(), MockLLM)
    finally:
        _drop_profile("content_production")


def test_module_run_passes_module_key():
    """ModuleAgent 经编排中枢透传 module_key，使模块内 LLM 上下文生效（冒烟）"""
    hub = get_hub()
    out = hub.run_module("content_production", {"action": "create_content"})
    assert out["module"] == "content_production"
    assert "content_generation" in out["result"]


# ---------------- P8-A3/A4：指令优先 + auto_run 开关 ----------------
def test_run_module_cycle_priority_first():
    hub = get_hub()
    # 提交一条用户指令（高优先）
    t = hub.submit(module="location_marketing", action="analyze_district",
                   payload={}, user="tester", priority=1)
    res = hub.run_module_cycle("location_marketing")
    assert res["ran"] == "instruction"
    # 任务应已执行
    task = hub.get_task(t["task_id"])
    assert task["status"] == "done"


def test_run_module_cycle_respects_auto_run_off():
    try:
        _make_profile("system_admin", auto_run=False)
        hub = get_hub()
        # 无待执行指令时，auto_run=false -> 空闲（不跑自动任务）
        res = hub.run_module_cycle("system_admin")
        assert res["ran"] == "idle"
    finally:
        _drop_profile("system_admin")


def test_worker_lifecycle():
    w = DispatchWorker(get_hub())
    w.start()
    assert w._thread is not None and w._thread.is_alive()
    w.stop()
    assert w._thread is None


# ---------------- P8-B：管理台接口 ----------------
def test_console_returns_all_eleven_modules():
    from fastapi.testclient import TestClient
    from src.api.main import app

    with TestClient(app) as c:
        r = c.get("/api/v1/admin/console")
        assert r.status_code == 200
        assert len(r.json()["modules"]) == 11


def test_agents_center_aggregation():
    from fastapi.testclient import TestClient
    from src.api.main import app

    with TestClient(app) as c:
        r = c.get("/api/v1/agents/center")
        assert r.status_code == 200
        ags = r.json()["agents"]
        assert len(ags) == 11
        keys = {a["key"] for a in ags}
        assert {"knowledge_asset", "crm", "location_marketing", "system_admin"} <= keys
        for a in ags:
            assert a["display_name"] and isinstance(a["actions"], list)


def test_merchant_overview_quota():
    from fastapi.testclient import TestClient
    from src.api.main import app
    from src.services import rbac

    init_db()
    with SessionLocal() as s:
        from src.core.db.models import Merchant, UserAccount
        if not s.get(Merchant, 1):
            s.add(Merchant(id=1, name="测试商家", industry="本地生活", city="杭州"))
        s.query(UserAccount).filter_by(username="m_p8").delete()
        s.add(UserAccount(username="m_p8", password=rbac.hash_password("pw"),
                          role="merchant", merchant_id=1))
        s.commit()
    tok = rbac.create_token("m_p8", "merchant", tenant_id=1)
    with TestClient(app) as c:
        r = c.get("/api/v1/tenant/overview", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200
        j = r.json()
        assert j["merchant_id"] == 1
        assert "usage" in j and "subaccount" in j["usage"]
        # 子账号达上限时应返回 code=-1
        from src.services import package_limits as pl
        try:
            with SessionLocal() as s:
                from src.core.db.models import Package, Order
                pkg = s.query(Package).filter_by(name="__p8tmp").first()
                if not pkg:
                    pkg = Package(name="__p8tmp", features={"subaccount": 0})
                    s.add(pkg); s.commit(); s.refresh(pkg)
                s.query(Order).filter_by(merchant_id=1).delete()
                s.add(Order(merchant_id=1, package_id=pkg.id, amount=0))
                s.commit()
            r2 = c.post("/api/v1/tenant/subaccounts",
                       headers={"Authorization": f"Bearer {tok}"},
                       json={"username": "sub_p8", "password": "pw"})
            assert r2.json().get("code") == -1
        finally:
            with SessionLocal() as s:
                from src.core.db.models import Order
                s.query(Order).filter_by(merchant_id=1).delete()
                s.commit()


# ---------------- P8-C：迁移幂等 ----------------
def test_migrate_idempotent():
    import scripts.migrate as m
    m.main()  # 第一次
    m.main()  # 第二次不应抛错
    init_db()
    with SessionLocal() as s:
        assert s.query(MP).count() >= 0  # 表存在即可
