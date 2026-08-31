"""P9-E 验证：大小模型协同（角色路由 / 小模型任务 / 模型画像 API 增强 / 模块集成）。

默认 Mock 模式，零 API Key。覆盖 G1–G7：
- G1/G2：工厂按 (模块, 角色) 路由，embedding 角色永不误用大模型 chat LLM
- G3：向量库使用 embedding 角色小模型（无画像时回落轻量默认编码器）
- G4：分类/清洗/校验三类小模型任务（Mock 规则回退）
- G5/G6：模型画像 API 新增 role/status/edge/quantization、/test、/registry、/status、按角色绑定
- 集成：knowledge_asset 入库清洗 / content 生成格式校验
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import settings
from src.core.db.engine import init_db, SessionLocal
from src.core.db.models import ModelProfile as MP
from src.core.llm.mock import MockLLM
from src.services.small_tasks import classify_intent, clean_text, validate_format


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
    ra, sk = settings.require_auth, settings.secret_key
    yield
    settings.require_auth, settings.secret_key = ra, sk


# ---------------- G4：小模型任务（Mock 规则回退） ----------------
def test_classify_intent_mock():
    r = classify_intent("什么是 GEO？")
    assert r["category"] in ("定义", "对比", "操作指南", "采购类", "问题排查", "其他")
    assert r["source"] == "mock"


def test_clean_text_dedup():
    line = "这是一条会被保留的重复行内容"
    r = clean_text(f"{line}\n{line}\n这是另一条有效内容超过十个字符的文字\n短")
    assert r["cleaned"].count("会被保留的重复行") == 1
    assert "短" not in r["cleaned"]


def test_validate_format_detects():
    v = validate_format('{"@context":1,"@type":"Brand"} 问:什么？ 答:好的。')
    assert v["jsonld"] is True
    assert v["faq"] is True


# ---------------- G1/G2：工厂角色路由 ----------------
def test_get_embed_llm_never_uses_reasoning_llm():
    from src.core.llm.factory import get_embed_llm, get_llm_for_module

    # 默认无画像：embedding 回落 Mock，而非模块 reasoning LLM
    assert isinstance(get_embed_llm("monitoring"), MockLLM)


def test_role_routing_fallback_chain():
    from src.core.llm.factory import _resolve_module_llm

    # 无 DB 画像时应返回 None（不抛异常）
    assert _resolve_module_llm("__nonexistent_module__", "embedding") is None


def test_get_llm_accepts_role():
    from src.core.llm.factory import get_llm

    llm = get_llm(module_key="knowledge_asset", role="classification")
    assert llm is not None


# ---------------- G5/G6：模型画像 API 增强 ----------------
def test_profile_role_status_edge_fields_and_registry():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    init_db()
    # 创建小模型 embedding 画像（启用态，含 edge/quantization 元数据）
    c = client.post("/api/v1/model-profiles", json={
        "name": "小模型-向量", "module": "", "role": "embedding", "provider": "mock",
        "model": "bge-small", "tier": "small", "status": "active",
        "deploy_mode": "api", "edge": "localhost:8080", "quantization": "q4",
    }, headers=h)
    assert c.status_code == 200
    pid = c.json()["id"]
    assert c.json()["edge"] == "localhost:8080"
    assert c.json()["quantization"] == "q4"
    assert c.json()["status"] == "active"
    # 注册表按 role 分组（仅 active）
    reg = client.get("/api/v1/model-profiles/registry", headers=h)
    assert "embedding" in reg.json()["roles"]
    assert any(p["id"] == pid for p in reg.json()["by_role"]["embedding"])
    # 测试连通（mock 模式）
    t = client.post(f"/api/v1/model-profiles/{pid}/test", headers=h)
    assert t.status_code == 200 and "ok" in t.json()
    # 停用
    s = client.patch(f"/api/v1/model-profiles/{pid}/status", json={"status": "disabled"}, headers=h)
    assert s.json()["status"] == "disabled"


def test_bind_by_role_upsert():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    init_db()
    # 先建一个源大模型画像
    src = client.post("/api/v1/model-profiles", json={
        "name": "源-大模型", "module": "", "provider": "mock", "model": "deepseek-chat",
        "tier": "large", "deploy_mode": "api",
    }, headers=h).json()
    # 按 (knowledge_asset, reasoning) 一键绑定并复制参数
    b = client.post("/api/v1/model-profiles/bind", json={
        "module": "knowledge_asset", "role": "reasoning", "copy_from": src["id"],
    }, headers=h)
    assert b.status_code == 200
    assert b.json()["module"] == "knowledge_asset"
    assert b.json()["role"] == "reasoning"
    assert b.json()["model"] == "deepseek-chat"
    # 幂等：再次绑定同一 (module, role) 应更新而非新建
    b2 = client.post("/api/v1/model-profiles/bind", json={
        "module": "knowledge_asset", "role": "reasoning", "model": "updated-model",
    }, headers=h)
    assert b2.json()["model"] == "updated-model"
    with SessionLocal() as s:
        cnt = s.query(MP).filter_by(module="knowledge_asset", role="reasoning").count()
    assert cnt == 1


# ---------------- 集成：模块内小模型调用 ----------------
def test_knowledge_asset_uses_clean_task():
    from src.agents.modules.knowledge_asset import KnowledgeAssetModule

    res = KnowledgeAssetModule()._build_kg()
    assert "clean_info" in res["result"]
    assert "cleaned" in res["result"]["clean_info"]


def test_content_generation_uses_validate_format():
    from src.agents.content_generation_agent import ContentGenerationAgent
    from src.core.graph.state import GeoState

    state: GeoState = {"business": {"name": "测试品牌", "industry": "餐饮", "city": "北京"}}
    out = ContentGenerationAgent().run(state)
    assert "format_check" in out
    assert "jsonld" in out["format_check"]
