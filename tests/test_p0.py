"""P0 基础闭环补齐测试：知识图谱/实体、三维度诊断、竞品监测兜底、内容质检。"""
from __future__ import annotations

import pytest

from src.core.config import ModelProvider, settings
from src.core.dispatch import get_hub
from src.core.kg import ConsistencyCheck, EntityExtractor, KnowledgeGraph
from src.memory.store import set_business
from src.tools import search_tool
from src.tools.geo_diagnostic import diagnose_three_dimensions
from src.tools.quality_tool import check_quality


@pytest.fixture(autouse=True)
def _force_mock():
    settings.provider = ModelProvider.MOCK
    set_business({
        "name": "杭州XX门店", "industry": "本地生活", "city": "杭州",
        "geo_scope": "西湖区", "description": "杭州XX门店提供本地生活服务，联系电话13800001111，价格199元。",
        "merchant_id": 1,
    })
    yield


def test_entity_extraction():
    ex = EntityExtractor()
    ents = ex.extract("杭州XX公司提供本地生活服务，电话13800001111，价格199元，详见https://example.com")
    types = {e["type"] for e in ents}
    assert "location" in types
    assert "organization" in types
    assert "电话" in types
    assert "价格" in types
    assert "网址" in types


def test_consistency_detects_conflict():
    cc = ConsistencyCheck()
    docs = [
        {"doc_id": "a", "entities": [{"entity": "13800001111", "type": "电话", "value": "13800001111"}]},
        {"doc_id": "b", "entities": [{"entity": "13800002222", "type": "电话", "value": "13800002222"}]},
    ]
    issues = cc.check(docs)
    assert len(issues) == 1
    assert issues[0]["type"] == "电话"


def test_knowledge_graph_relations():
    kg = KnowledgeGraph()
    kg.add_document("b", "杭州XX公司提供本地生活服务，位于杭州")
    assert any(e["type"] == "brand" or e["type"] == "organization" for e in kg.entities())
    rels = kg.relations()
    assert any(r["predicate"] == "位于" for r in rels)


def test_three_dimensions():
    d = diagnose_three_dimensions("杭州XX门店提供本地生活服务。\n## 服务\n常见问题？我们支持。据数据显示口碑良好。", business={"name": "杭州XX门店"})
    assert {"visibility", "authority", "structure", "overall"} <= set(d.keys())
    assert 0 <= d["overall"] <= 100


def test_competitor_monitor_fallback(monkeypatch):
    monkeypatch.delenv("COMPETITOR_API_URL", raising=False)
    res = search_tool.competitor_monitor("本地生活", ["竞品A", "竞品B"], real=True)
    assert isinstance(res, list) and len(res) == 2  # 真实未配置 -> 回退 Mock
    assert "competitor" in res[0]


def test_quality_check():
    r = check_quality("杭州XX门店提供本地生活服务。\n## 服务\n常见问题？支持。据数据显示良好。", keyword="杭州XX门店")
    assert "score" in r and "passed" in r and "dimensions" in r
    assert 0 <= r["score"] <= 100


def test_module_build_knowledge_graph():
    out = get_hub().run_module("knowledge_asset", {"action": "build_knowledge_graph"})
    assert out["module"] == "knowledge_asset"
    assert "entities" in out["result"]
    assert out["result"]["entity_count"] > 0


def test_module_diagnose():
    out = get_hub().run_module("insight_strategy", {"action": "diagnose"})
    assert out["action"] == "diagnose"
    assert "overall" in out["result"]


def test_module_quality_check():
    out = get_hub().run_module("optimization", {
        "action": "quality_check",
        "payload": {"text": "杭州XX门店提供本地生活服务。\n## 服务\n常见问题？支持。", "keyword": "杭州XX门店"},
    })
    assert out["action"] == "quality_check"
    assert "score" in out["result"]
