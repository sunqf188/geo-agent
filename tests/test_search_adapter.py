"""AI 搜索监测适配器 测试。"""
from __future__ import annotations

import pytest

from src.tools.search_tool import MockAdapter, PlaywrightAdapter, probe_mention, register_adapter


def test_mock_adapter_returns_platforms():
    res = MockAdapter().query("品牌X", "好吗")
    assert len(res) == 4
    assert all("mention_rate" in r and "rank" in r for r in res)


def test_probe_mention_routes_to_adapter():
    res = probe_mention("品牌X", "好吗", adapter="mock")
    assert len(res) == 4


def test_playwright_adapter_is_placeholder():
    with pytest.raises(NotImplementedError):
        PlaywrightAdapter().query("品牌X", "好吗")


def test_register_custom_adapter():
    from src.tools.search_tool import AIQueryAdapter

    class FakeImpl(AIQueryAdapter):
        def query(self, brand, question):
            return [{"platform": "test", "engine": "test", "mention_rate": 1.0, "rank": 1}]

    register_adapter("fake", FakeImpl())
    assert probe_mention("b", "q", adapter="fake")[0]["platform"] == "test"
