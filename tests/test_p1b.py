"""P1 / 白皮书 2.1 验证：影响力维度 + 三维归因（意图-情感-影响力）。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import settings
from src.core.db.engine import SessionLocal, init_db
from src.core.db.models import CitationMatch, RankSnapshot
from src.services.influence import attribution_3d, influence_score


def _client():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    app = __import__("src.api.main", fromlist=["app"]).app
    return TestClient(app)


def _admin_token(client):
    from src.services import rbac

    return rbac.login("admin", "admin")


def test_influence_components():
    init_db()
    brand = "品牌P1影响力唯一"
    with SessionLocal() as s:
        s.add(RankSnapshot(merchant_id=0, platform="豆包", question="q", rank=1, mention_rate=0.8))
        s.add(RankSnapshot(merchant_id=0, platform="Kimi", question="q", rank=2, mention_rate=0.6))
        s.add(CitationMatch(question="q", platform="豆包", brand=brand,
                            matched_asset="x", score=0.9, implicit=True, threshold=0.6))
        s.commit()
    inf = influence_score(0, brand)
    assert "influence" in inf and "components" in inf
    assert inf["components"]["citation_rate"] == 1.0
    assert inf["components"]["mention_rate"] > 0


def test_attribution_3d_keys():
    r = attribution_3d("北京哪家门店靠谱")
    assert set(["intent", "sentiment", "influence"]).issubset(r.keys())


def test_influence_api():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    init_db()
    with SessionLocal() as s:
        s.add(RankSnapshot(merchant_id=0, platform="豆包", question="q", rank=1, mention_rate=0.7))
        s.commit()
    r1 = client.get("/api/v1/analytics/influence", headers=h)
    assert r1.status_code == 200 and "influence" in r1.json()
    r2 = client.get("/api/v1/analytics/attribution3d?question=北京哪家好", headers=h)
    assert r2.status_code == 200 and "intent" in r2.json()
