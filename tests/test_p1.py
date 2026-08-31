"""P1 能力补全测试：拓词 4-Agent / 知识图谱 FAQ / 质量增强 / GEO-Trace / 大屏数据。"""
from __future__ import annotations

from src.agents.modules.knowledge_asset import KnowledgeAssetModule
from src.core.graph.supervisor import Orchestrator
from src.core.graph.state import GeoState
from src.integrations.publish import issue_trace
from src.tools.quality_tool import quality_report


def _biz_state() -> GeoState:
    return {
        "task_id": "t",
        "business": {"name": "测试品牌", "industry": "餐饮", "city": "杭州"},
        "messages": [],
    }


def test_keyword_expansion_pipeline():
    o = Orchestrator()
    for n in ("keyword_expansion", "kw_explorer", "kw_simulator", "kw_evaluator", "kw_grader"):
        assert n in o.list_agents()
    state = o.run_single("keyword_expansion", _biz_state())
    ek = state.get("expanded_keywords", {})
    assert ek.get("total", 0) > 0
    assert set(ek) >= {"基础", "进阶", "高阶"}


def test_knowledge_graph_faq():
    res = KnowledgeAssetModule().run_instruction({"action": "build_knowledge_graph"})
    result = res["result"]
    assert "faq_pairs" in result and len(result["faq_pairs"]) >= 1
    assert "entities" in result


def test_quality_report_enhanced():
    r = quality_report("这是一段测试内容，包含绝对化用语最优质。", keyword="测试")
    assert "typo" in r["dimensions"]
    assert "logic" in r["dimensions"]
    # 含绝对化用语应触发逻辑维度扣分
    assert r["dimensions"]["logic"] < 100


def test_geo_trace_issue():
    trace = issue_trace({"title": "标题", "body": "正文"})
    assert trace["content_id"] and trace["fingerprint"]
    assert len(trace["fingerprint"]) == 32
