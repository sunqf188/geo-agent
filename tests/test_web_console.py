"""M1 网页控制台测试：落地页/登录/控制台/管理后台均可访问（HTML）。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import ModelProvider, settings


@pytest.fixture(autouse=True)
def _mock():
    settings.provider = ModelProvider.MOCK
    yield


def _client():
    return TestClient(__import__("src.api.main", fromlist=["app"]).app)


def test_landing_page():
    r = _client().get("/")
    assert r.status_code == 200
    assert "GEO/AEO" in r.text


def test_login_page():
    assert _client().get("/login").status_code == 200


def test_console_page():
    assert _client().get("/console").status_code == 200


def test_admin_page():
    assert _client().get("/admin").status_code == 200


def test_healthz():
    assert _client().get("/healthz").json()["status"] == "ok"
