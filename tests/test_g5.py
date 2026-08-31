"""G5 验证：大小模型协同轻量管道 + E-E-A-T 审核层 + 入口层兜底。

全部在 Mock 环境下验证「真实模型缺失即安全降级」与「大/小模型双路径并存」。
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import settings
from src.services import small_tasks, review
from src.core.dispatch import get_hub


def test_preprocess_collection_mock():
    out = small_tasks.preprocess_collection(
        ["  品牌推荐内容  ", "x" * 5, {"question": "北京 推荐"}], module_key="monitoring"
    )
    assert out["source"] in ("mock", "small_model")
    assert out["kept"] >= 1
    assert "cleaned" in out


def test_batch_generate_mock_template():
    out = small_tasks.batch_generate(
        {"keywords": ["品牌服务"], "platforms": ["小红书"], "count": 1}, module_key="content_production"
    )
    assert out["items"], "批量生成应至少返回 1 条"
    assert out["items"][0]["platform"] == "小红书"
    assert out["source"] in ("mock", "small_model")


def test_generate_report_mock():
    out = small_tasks.generate_report({"mention_rate": 0.42, "rank": 3}, module_key="monitoring")
    assert "report" in out and out["report"]
    assert out["source"] in ("mock", "small_model")


def test_diagnose_structured_detects_missing():
    out = small_tasks.diagnose_structured(
        [{"field": "name", "value": "A"}, {"field": "city", "value": "北京"}, {"field": "city", "value": "上海"}],
        module_key=None,
    )
    joined = " ".join(out["issues"])
    assert "缺失关键字段" in joined or "多值冲突" in joined
    assert out["source"] in ("mock", "small_model")


def test_review_factual_mock():
    r = review.review_factual("我们提供服务，全国第一，100% 治愈。", module_key="content_production")
    assert "passed" in r and "score" in r and "issues" in r
    assert r["source"] in ("mock", "large_model")


def test_resolve_command_keyword_primary_and_intent_fallback():
    # 主路径：关键词精确匹配
    mod, act, _ = __import__("src.agents.customer_service_agent", fromlist=["resolve_command"]).resolve_command("生成内容")
    assert mod == "content_production" and act == "create_content"
    # 兜底：无关键词但命中意图分类（采购类 -> business_conversion）
    mod2, act2, pl2 = __import__(
        "src.agents.customer_service_agent", fromlist=["resolve_command"]
    ).resolve_command("你们这个服务多少钱能买")
    assert mod2 == "business_conversion" and act2 == "convert"
    assert pl2.get("intent_category") == "采购类"


def test_content_module_batch_generate_path():
    hub = get_hub()
    res = hub.run_module("content_production", {"action": "batch_generate",
                                                 "payload": {"keywords": ["GEO"], "count": 1}})
    assert res["action"] == "batch_generate"
    assert res["result"]["items"]


def test_monitoring_report_light_path():
    hub = get_hub()
    res = hub.run_module("monitoring", {"action": "report_light",
                                        "payload": {"metrics": {"mention_rate": 0.5}}})
    assert res["action"] == "report_light"
    assert res["result"]["report"]


def test_review_endpoint():
    settings.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    r = client.post("/api/v1/review", json={"text": "我们全国第一，100% 有效。", "module_key": "content_production"})
    assert r.status_code == 200
    j = r.json()
    assert "score" in j and "issues" in j
    settings.require_auth = False
