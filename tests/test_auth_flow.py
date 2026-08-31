"""M1 认证全套测试：Admin/123456789 种子、首次强制改密、二次登录。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import ModelProvider, settings
from src.services import rbac


@pytest.fixture(autouse=True)
def _mock():
    settings.provider = ModelProvider.MOCK
    yield


@pytest.fixture
def client():
    rbac.seed_default_admin()  # 保证 Admin 种子存在（不依赖 startup 事件）
    return TestClient(__import__("src.api.main", fromlist=["app"]).app)


def test_seed_admin_force_change(client):
    r = client.post("/api/v1/auth/login", json={"username": "Admin", "password": "123456789"})
    assert r.status_code == 200
    body = r.json()
    assert body.get("must_change_password") is True
    assert "token" not in body or body.get("token") is None


def test_wrong_password(client):
    r = client.post("/api/v1/auth/login", json={"username": "Admin", "password": "wrong"})
    assert r.status_code != 200


def test_change_password_then_relogin(client):
    first = client.post("/api/v1/auth/login", json={"username": "Admin", "password": "123456789"}).json()
    assert first["must_change_password"] is True
    ch = client.post(
        "/api/v1/auth/change-password",
        json={"username": "Admin", "old_password": "123456789", "new_password": "NewPass@2026"},
    )
    assert ch.status_code == 200
    second = client.post("/api/v1/auth/login", json={"username": "Admin", "password": "NewPass@2026"})
    assert second.status_code == 200
    assert second.json().get("token")
    assert client.post("/api/v1/auth/login", json={"username": "Admin", "password": "123456789"}).status_code != 200
    # 复原为初始密码，避免影响其它用例
    client.post(
        "/api/v1/auth/change-password",
        json={"username": "Admin", "old_password": "NewPass@2026", "new_password": "123456789"},
    )
