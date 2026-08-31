"""P2 完善与扩展集成测试。"""
from __future__ import annotations

from src.integrations import CompetitorRadar, PaidMediaPublisher
from src.services.dashboard import health_score
from src.tools.channel_tool import publish as channel_publish
from src.tools.intent_tool import tag_intent
from src.tools.platform_rules import adapt_for_platform


def test_platform_rules_adapt():
    r = adapt_for_platform("小红书", "x" * 2000)
    assert r["truncated"] is True
    assert r["tone"] == "亲切种草"
    zhihu = adapt_for_platform("知乎", "短内容")
    assert zhihu["truncated"] is False


def test_paid_media_publisher_mock():
    pub = PaidMediaPublisher(mode="force_mock")
    res = pub.publish_paid({"title": "t", "body": "b"}, media="综合媒体")
    assert res["mock"] is True and res["status"] == "queued"


def test_intent_tag():
    assert tag_intent("杭州餐饮哪家好") == "信息型"
    assert tag_intent("价格多少钱") == "交易型"
    assert tag_intent("和竞品对比") == "对比型"
    assert tag_intent("是什么") == "导航型"


def test_competitor_deep_scan():
    radar = CompetitorRadar(mode="force_mock")
    out = radar.deep_scan("本地生活", ["竞品A", "竞品B"])
    assert len(out) == 2
    assert "negative_rate" in out[0] and "core_media_position" in out[0]


def test_health_score():
    h = health_score(1)
    assert "health" in h and "checklist" in h
    assert isinstance(h["checklist"], list) and h["checklist"]


def test_channel_publish_uses_platform_rules():
    res = channel_publish([{"platform": "小红书", "title": "t", "body": "y" * 1500}], schedule="now")
    assert "小红书" in res["published_to"] + res["blocked"]


def test_flywheel_end_to_end():
    from src.integrations.flywheel import run_flywheel

    out = run_flywheel(1)
    for k in ("monitoring", "insight", "production", "distribution"):
        assert k in out
