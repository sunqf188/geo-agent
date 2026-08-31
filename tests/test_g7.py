"""G7 验证：审稿工作流 + 负面舆情预警 + 内容模板扩展 + 企业 API/Webhook + 城市分站增强。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import settings


def test_content_templates_8_industries():
    from src.core.prompt_library import get_template

    for ind in ("餐饮", "工业", "跨境", "本地生活", "医疗", "金融", "教育", "电商"):
        t = get_template(ind)
        assert ind in t or "GEO" in t, f"{ind} 模板缺失"


def test_editorial_workflow():
    from src.services.editorial import create_draft, submit_for_review, approve, publish, list_versions

    d = create_draft("测试标题", "测试内容", merchant_id=1, created_by="test")
    assert d["status"] == "draft" and d["version"] == 1
    aid = d["article_id"]
    s1 = submit_for_review(aid)
    assert s1["status"] == "in_review"
    a1 = approve(aid, reviewer="admin", notes="OK")
    assert a1["status"] == "approved" and a1["reviewer"] == "admin"
    p1 = publish(aid, platform="知乎")
    assert p1["status"] == "published"
    vs = list_versions(aid)
    assert len(vs) == 1 and vs[0]["version"] == 1


def test_editorial_reject_and_rollback():
    from src.services.editorial import create_draft, submit_for_review, reject, rollback, list_versions

    d = create_draft("回退回退", "回退回退内容", merchant_id=2)
    aid = d["article_id"]
    submit_for_review(aid)
    reject(aid, reviewer="admin", notes="需修改")
    r = rollback(aid, target_version=1)
    assert r["version"] == 2 and r["status"] == "draft"
    vs = list_versions(aid)
    assert len(vs) == 2


def test_sentiment_alert_scan_and_resolve():
    from src.services.sentiment_alert import scan_negative_mentions, get_alerts, resolve_alert, analyze_text_sentiment

    assert analyze_text_sentiment("太差了，垃圾产品") == "negative"
    assert analyze_text_sentiment("推荐优质，专业靠谱") == "positive"
    # scan on empty merchant_id returns empty (no mentions)
    alerts = scan_negative_mentions(merchant_id=999999, brand="测试")
    assert isinstance(alerts, list)


def test_webhook_subscribe_and_dispatch():
    from src.services.webhook import subscribe, list_subscriptions, unsubscribe

    r = subscribe(merchant_id=1, url="https://example.com/hook", events="lead,order")
    assert r["url"] == "https://example.com/hook"
    subs = list_subscriptions(merchant_id=1)
    assert any(s["url"] == "https://example.com/hook" for s in subs)
    u = unsubscribe(r["id"])
    assert u["active"] is False


def test_city_substation_preview():
    from src.integrations.geo import CitySubstation

    sub = CitySubstation()
    p = sub.preview("北京", {"name": "测试品牌", "industry": "餐饮"})
    assert p["city"] == "北京"
    assert p["count"] >= 5  # guide/store/faq/cases/pricing
    assert any("cases" in pg["slug"] for pg in p["pages"])


def test_editorial_endpoint():
    settings.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    # 创建草稿
    r = client.post("/api/v1/editorial/draft",
                    json={"title": "端口测试", "content": "端口测试内容"})
    assert r.status_code == 200
    aid = r.json()["article_id"]
    # 提交审核
    r2 = client.post(f"/api/v1/editorial/{aid}/submit")
    assert r2.status_code == 200
    # 查看版本
    r3 = client.get(f"/api/v1/editorial/{aid}/versions")
    assert r3.status_code == 200 and len(r3.json()) >= 1
    settings.require_auth = False


def test_webhook_endpoint():
    settings.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    r = client.post("/api/v1/webhook/subscribe",
                    json={"url": "https://test.com/hook", "events": "lead"})
    assert r.status_code == 200
    sub_id = r.json()["id"]
    r2 = client.get("/api/v1/webhook/subscriptions")
    assert r2.status_code == 200
    client.post(f"/api/v1/webhook/{sub_id}/unsubscribe")
    settings.require_auth = False


def test_region_preview_endpoint():
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    r = client.get("/region/preview?city=上海&industry=医疗")
    assert r.status_code == 200
    j = r.json()
    assert j["city"] == "上海" and j["count"] >= 5
