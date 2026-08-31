"""P3 全量补齐测试：B/G/H/L/K/I/A/C/D/E/F/J。"""
from __future__ import annotations

import json
import os
import shutil

from fastapi.testclient import TestClient

from src.agents.modules.knowledge_asset import KnowledgeAssetModule
from src.core.graph.supervisor import Orchestrator
from src.core.kg.industry import enrich_entities
from src.core.prompt_library import get_template
from src.integrations import CitySubstation, CompetitorRadar, PlatformProbe
from src.services.compliance import check_policy
from src.tools.content_gap import diagnose_gap
from src.tools.geo_diagnostic import diagnose_full
from src.tools.nap_check import check_nap
from src.tools.schedule_planner import plan_schedule


def test_b_content_gap():
    o = Orchestrator()
    assert "content_gap" in o.list_agents()
    state = o.run_single("content_gap", {
        "task_id": "t", "business": {"name": "测试", "industry": "餐饮", "city": "杭州"}, "messages": [],
    })
    assert isinstance(state.get("content_gaps"), list)


def test_g_sentiment_in_probe():
    probe = PlatformProbe(mode="force_mock")
    res = probe.probe("品牌X", "推荐哪家")
    assert "sentiment" in res[0]


def test_h_interception_rate():
    radar = CompetitorRadar(mode="force_mock")
    out = radar.deep_scan("本地生活", ["竞品A", "竞品B"])
    assert "interception_rate" in out[0]


def test_l_diagnose_full():
    d = diagnose_full("## 标题\n据报告显示本店优质。FAQ？答：是。https://e.com", {"industry": "餐饮"})
    assert "dimensions" in d and len(d["dimensions"]) >= 16
    assert "overall" in d


def test_k_prompt_template():
    t = get_template("工业", "知乎")
    assert t and "工业" in t


def test_i_schedule_planner():
    r = plan_schedule([{"platform": "小红书"}, {"platform": "知乎"}], strategy="spread")
    assert r["time_slots"] and r["platform_mix"]


def test_a_citation_sources():
    radar = CompetitorRadar(mode="force_mock")
    out = radar.citation_sources("本地生活", ["竞品A"])
    assert out and "sources" in out[0]


def test_c_nap_check():
    issues = check_nap(
        {"大众点评": {"name": "品牌A", "address": "路1", "phone": "111"}},
        {"name": "品牌A", "address": "路1", "phone": "999"},
    )
    assert any(i["field"] == "phone" for i in issues)


def test_d_four_level_substation():
    sub = CitySubstation(mode="force_mock")
    res = sub.generate_tree("浙江省", "杭州市", "西湖区", "文三路商圈", {"name": "品牌", "industry": "餐饮"})
    assert res["tree"] and res["written_files"]
    base = os.path.join("data", "substations", "浙江省")
    if os.path.isdir(base):
        shutil.rmtree(base)


def test_e_industry_enrich():
    ents = enrich_entities([{"entity": "数控机床", "type": "product", "value": "数控机床"}], "工业")
    assert ents[0].get("industry_term") is True


def test_f_policy_check():
    load = check_policy("采用旧标准生产")
    assert load["ok"] is False and load["outdated"]


def test_j_region_route():
    from src.api.main import app

    c = TestClient(app)
    r = c.get("/region", params={"region": "杭州"})
    assert r.status_code == 200
