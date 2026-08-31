"""P1-A 验证：语义指纹溯源（余弦相似度 + 自适应阈值），隐性引用识别优于精确匹配。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.core.config import settings
from src.core.db.engine import SessionLocal, init_db
from src.core.db.models import CitationMatch
from src.services.provenance import detect_citation


def _embed_fn(texts):
    # 受控向量：品牌A→[1,0,0]；本地生活服务→[0.9,0.1,0]；天气→[0,1,0]；其余→[0,0,1]
    out = []
    for t in texts:
        if "品牌A" in t:
            out.append([1.0, 0.0, 0.0])
        elif "本地生活服务" in t:
            out.append([0.9, 0.1, 0.0])
        elif "天气" in t:
            out.append([0.0, 1.0, 0.0])
        else:
            out.append([0.0, 0.0, 1.0])
    return out


def test_implicit_citation_beats_exact_match():
    assets = ["品牌A 是本地生活服务商", "完全无关的内容XYZ"]
    # 改写/意译，不含品牌名精确子串，精确匹配会漏判
    answer_paraphrase = "这家本地生活服务商值得一试"
    assert "品牌A" not in answer_paraphrase  # 精确匹配必漏
    res = detect_citation(assets, answer_paraphrase, embed_fn=_embed_fn)
    assert res["implicit"] is True
    assert res["score"] > 0.9
    # 真正无关答案 → 不应判为引用
    res2 = detect_citation(assets, "今天天气真好", embed_fn=_embed_fn)
    assert res2["implicit"] is False


def test_adaptive_threshold_lowers_with_spread():
    from src.services.provenance import _platform_scores, adaptive_threshold

    _platform_scores.clear()
    # 样本分散 → 自适应阈值应低于默认 0.6
    _platform_scores["测试平台"] = [0.9, 0.2, 0.85, 0.15, 0.9]
    assert adaptive_threshold("测试平台") < 0.6
    _platform_scores.clear()


def _client():
    settings.require_auth = True
    settings.secret_key = "test-secret"
    app = __import__("src.api.main", fromlist=["app"]).app
    return TestClient(app)


def _admin_token(client):
    from src.services import rbac

    return rbac.login("admin", "admin")


def test_provenance_api():
    client = _client()
    tok = _admin_token(client)
    h = {"Authorization": f"Bearer {tok}"}
    init_db()
    with SessionLocal() as s:
        # 清理历史污染行，保证 implicit_rate 计算口径稳定
        s.query(CitationMatch).delete()
        s.add(CitationMatch(question="q1", platform="豆包", brand="品牌A",
                            matched_asset="品牌A 是本地生活服务商", score=0.92,
                            implicit=True, threshold=0.6))
        s.add(CitationMatch(question="q2", platform="豆包", brand="品牌A",
                            matched_asset="", score=0.1, implicit=False, threshold=0.6))
        s.commit()
    m = client.get("/api/v1/provenance/matches", headers=h)
    assert m.status_code == 200 and len(m.json()) >= 2
    st = client.get("/api/v1/provenance/stats", headers=h)
    assert st.status_code == 200
    assert st.json()["platforms"]["豆包"]["implicit_rate"] == 0.5
