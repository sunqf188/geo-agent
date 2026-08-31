"""P0 真实外联集成测试：默认 Mock 不破，真实路径可插拔、可回退。"""
from __future__ import annotations

import os

from src.integrations import CitySubstation, HotArticleCrawler, MediaPublisher, PlatformProbe
from src.tools.search_tool import RealLLMProbeAdapter, probe_mention


def test_real_probe_adapter_offline_returns_empty():
    # 未配置任何真实平台 Key 时（mock 环境），真实适配器跳过所有平台，返回空 -> monitor 回退 Mock
    adapter = RealLLMProbeAdapter()
    res = adapter.query("某品牌", "哪家好")
    assert isinstance(res, list)
    assert res == []


def test_platform_probe_falls_back_to_mock():
    from src.core.config import ModelProvider

    probe = PlatformProbe(mode="force_mock")
    res = probe.probe("品牌X", "推荐哪家")
    assert res and res[0]["platform"] != "error"
    assert res[0].get("real") is not True  # 回退到了 mock 路径


def test_publisher_force_mock(monkeypatch):
    pub = MediaPublisher(mode="force_mock")
    res = pub.publish({"title": "t", "body": "b"}, platforms=["微信"])
    assert res["mock"] is True
    assert "微信" in res["published_to"]


def test_publisher_real_blocked_without_connector(monkeypatch):
    # 强制真实但无任何连接器配置 -> 该平台进入 blocked，不抛错
    for k in list(os.environ):
        if k.startswith("MEDIA_"):
            monkeypatch.delenv(k, raising=False)
    pub = MediaPublisher(mode="force_real")
    res = pub.publish({"title": "t", "body": "b"}, platforms=["微信"])
    assert res["mock"] is False
    assert "微信" in res["blocked"]


def test_publisher_connector_url_resolution(monkeypatch):
    monkeypatch.setenv("MEDIA_微信_URL", "http://example.com/wx")
    pub = MediaPublisher(mode="auto")
    assert pub._connector_url("微信") == "http://example.com/wx"
    assert pub._real_configured() is True


def test_crawler_mock():
    crawler = HotArticleCrawler(mode="force_mock")
    items = crawler.crawl(3)
    assert len(items) >= 1
    assert items[0]["source"] == "mock"


def test_city_substation_writes_files():
    sub = CitySubstation(mode="force_mock")
    res = sub.generate("测试市", business={"name": "测试商家", "industry": "餐饮"})
    assert res["geohash"]
    assert len(res["written_files"]) == len(res["pages"])
    # 清理生成的文件
    import shutil

    base = os.path.join("data", "substations", "测试市")
    if os.path.isdir(base):
        shutil.rmtree(base)
