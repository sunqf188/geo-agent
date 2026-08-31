"""G6 验证：小模型抽取/SEO标签/翻译/摘要 + 大模型 JSON-LD + 动态路由。

全部在 Mock 环境下验证「真实模型缺失即安全降级」与「动态按复杂度切换大/小模型」。
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import settings
from src.services import small_tasks, schema_gen, model_router
from src.core.dispatch import get_hub


def test_extract_structured_mock():
    html = "<html><head><title>品牌页</title><meta name='description' content='简介'></head><body><h1>主标题</h1><h2>副1</h2><h2>副2</h2></body></html>"
    out = small_tasks.extract_structured(html, module_key="knowledge_asset")
    assert out["title"] and out["markdown"]
    assert "主标题" in out["h1"] or "主标题" in out["markdown"]
    assert out["source"] in ("mock", "small_model")


def test_generate_seo_tags_mock():
    out = small_tasks.generate_seo_tags("北京 本地生活 服务 推荐 指南", module_key="content_production")
    assert out["slug"] and out["meta_keywords"] and out["short_title"]
    assert out["source"] in ("mock", "small_model")


def test_translate_mock():
    out = small_tasks.translate("你好世界", target_lang="en", module_key="content_production")
    assert out["target_lang"] == "en" and out["text"]
    assert out["source"] in ("mock", "small_model")


def test_summarize_mock():
    long = ("品牌服务介绍。" * 200)
    out = small_tasks.summarize(long, module_key="monitoring", max_chars=200)
    assert out["compressed"] is True
    assert len(out["summary"]) <= 200 + 20
    assert out["source"] in ("mock", "small_model")


def test_generate_schema_mock():
    out = schema_gen.generate_schema({"qa": [{"q": "是什么", "a": "是服务"}]}, schema_type="FAQ",
                                     module_key="optimization")
    sch = out["schema"]
    assert sch.get("@context") == "https://schema.org" and sch.get("@type") == "FAQ"
    assert out["source"] in ("mock", "large_model")


def test_model_router_complexity_and_dynamic_switch():
    complex_task = {"text": "请制定深度 GEO 策略规划，梳理实体与语义网络，并引用权威数据源做根因分析"}
    simple_task = {"text": "把这段 HTML 抽取并翻译、清洗格式化"}
    assert model_router.estimate_complexity(complex_task) > model_router.estimate_complexity(simple_task)
    assert model_router.select_role(complex_task) == "reasoning"
    assert model_router.select_role(simple_task) == "classification"
    # 阈值调到 1.0 后，任何任务都走小模型
    old = settings.dynamic_route_threshold
    settings.dynamic_route_threshold = 1.0
    try:
        assert model_router.select_role(complex_task) == "classification"
    finally:
        settings.dynamic_route_threshold = old


def test_content_module_new_actions():
    hub = get_hub()
    r1 = hub.run_module("content_production", {"action": "generate_seo_tags",
                                               "payload": {"text": "北京 生活 服务 指南"}})
    assert r1["action"] == "generate_seo_tags" and r1["result"]["slug"]
    r2 = hub.run_module("content_production", {"action": "translate_content",
                                               "payload": {"text": "你好", "target_lang": "en"}})
    assert r2["action"] == "translate_content" and r2["result"]["target_lang"] == "en"
    r3 = hub.run_module("content_production", {"action": "summarize_content",
                                               "payload": {"text": "内容介绍。" * 100, "max_chars": 120}})
    assert r3["action"] == "summarize_content" and r3["result"]["compressed"] is True


def test_optimization_generate_schema_action():
    hub = get_hub()
    r = hub.run_module("optimization", {"action": "generate_schema",
                                        "payload": {"schema_type": "FAQ", "qa": [{"q": "q", "a": "a"}]}})
    assert r["action"] == "generate_schema"
    assert r["result"]["schema"].get("@type") == "FAQ"


def test_monitoring_track_includes_brief():
    hub = get_hub()
    r = hub.run_module("monitoring", {"action": "track_ranking",
                                      "payload": {"questions": ["北京 服务 推荐"]}})
    assert "brief" in r["result"]


def test_model_router_endpoints():
    settings.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    pv = client.post("/api/v1/model-router/preview",
                     json={"task": {"text": "深度策略规划与实体语义网络分析"}, "module_key": ""})
    assert pv.status_code == 200 and pv.json()["route"] in ("large_model", "small_model")
    th = client.put("/api/v1/model-router/threshold", json={"threshold": 0.9})
    assert th.status_code == 200 and th.json()["threshold"] == 0.9
    settings.dynamic_route_threshold = 0.6
    settings.require_auth = False
