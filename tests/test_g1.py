"""G1 验证：自定义（任意 OpenAI 兼容）模型供应商 + 模型管理接口/页面。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import ModelProvider, settings
from src.core.llm.base import BaseLLM
from src.core.llm.factory import available_providers, get_llm
from src.core.config import settings as _s


def test_custom_in_available_providers():
    assert "custom" in available_providers()


def test_custom_provider_builds_without_error():
    # 无真实端点时优雅降级为 MockLLM；有依赖则返回 OpenAILikeLLM，均应为 BaseLLM 且不抛异常
    llm = get_llm(provider=ModelProvider.CUSTOM, base_url="http://127.0.0.1:9999/v1", model="x")
    assert isinstance(llm, BaseLLM)


def test_model_profiles_api_custom_crud():
    _s.require_auth = True
    _s.secret_key = "test-secret"
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    from src.services import rbac

    tok = rbac.login("admin", "admin")
    h = {"Authorization": f"Bearer {tok}"}
    # 创建自定义模型画像
    r = client.post("/api/v1/model-profiles", headers=h, json={
        "name": "我的自建模型", "provider": "custom", "model": "my-model",
        "tier": "large", "role": "reasoning", "base_url": "http://host:8000/v1",
    })
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    # 列表可见
    lst = client.get("/api/v1/model-profiles", headers=h)
    assert any(p["id"] == pid for p in lst.json())
    # 启用/停用（部署）
    t = client.patch(f"/api/v1/model-profiles/{pid}/status", headers=h, json={"status": "disabled"})
    assert t.json()["status"] == "disabled"
    # 删除
    d = client.delete(f"/api/v1/model-profiles/{pid}", headers=h)
    assert d.json()["deleted"] == pid
    _s.require_auth = False


def test_models_page_renders():
    _s.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    r = client.get("/models")
    assert r.status_code == 200
    assert "模型画像" in r.text
