"""P5 全量（轻+中）测试：8 子Agent架构 / 合规深化 / 报告 / 排位趋势 / 知识耦合版本 /
发布状态机 / 转化归因 / 异常预警 / 对话指令 / 重型Mock占位。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.core.dispatch import get_hub
from src.services import compliance, report, conversion, alert
from src.tools import rank_history, publish_state
from src.services import knowledge_version
from src.agents.customer_service_agent import resolve_command, command_catalog
from src.core.kg import coupling


def test_a1_eight_module_agents():
    hub = get_hub()
    keys = set(hub.modules.keys())
    for k in ("knowledge_asset", "insight_strategy", "content_production", "distribution",
             "monitoring", "optimization", "compliance", "system_admin"):
        assert k in keys, f"缺少模块 Agent: {k}"
    # 模块数达到 8
    assert len(hub.modules) >= 8


def test_g5_g9_compliance():
    # 极限词扫描（含扩展词）
    r = compliance.scan_sensitive("本产品是全球领先第一品牌，绝对有效")
    assert any("领先" in w or "第一品牌" in w or "绝对" in w for w in r)
    # 三阶干预 + 审计
    t = compliance.three_stage_check("国家级最佳疗效", stage="publish", industry="医疗")
    assert t["passed"] is False
    # 动态词库热更新
    compliance.add_word("违禁词X")
    assert "违禁词X" in compliance.scan_dynamic("这是违禁词X")
    compliance.del_word("违禁词X")
    # 行业规则
    assert "不承诺收益" in compliance.industry_rules("金融")
    # 合规模块 Agent 可调用
    out = get_hub().run_module("compliance", {"action": "scan", "payload": {"text": "绝对最佳"}})
    assert out["result"]["compliance"]["ok"] is False


def test_g1_report_export():
    res = report.export(1, fmt="html")
    assert res["format"] in ("html", "pdf")
    assert "<html" in res["content"]


def test_g2_rank_history():
    rank_history.record_rank(1, "豆包", "杭州装修推荐", 2, 0.8)
    trend = rank_history.get_trend(1)
    assert any(t["platform"] == "豆包" for t in trend)
    # monitoring 模块 track_ranking 动作
    out = get_hub().run_module("monitoring", {"action": "track_ranking", "payload": {"questions": ["品牌推荐"]}})
    assert out["action"] == "track_ranking"


def test_g3_g4_knowledge_reconcile_version():
    biz = {"name": "测试", "industry": "装修", "city": "杭州", "merchant_id": 0}
    rec = coupling.reconcile(biz)
    assert "updated_entities" in rec
    # 版本快照
    snap = knowledge_version.snapshot(0, {"entities": [{"text": "x"}]}, note="init")
    assert snap["ok"] is True
    versions = knowledge_version.list_versions(0)
    assert versions and versions[0]["version"] >= 1
    # 模块动作
    out = get_hub().run_module("knowledge_asset", {"action": "reconcile"})
    assert out["action"] == "reconcile"


def test_g11_publish_state():
    tid = publish_state.submit(1, "小红书", "标题")
    publish_state.done(tid)
    publish_state.failed(999999)  # 不存在的任务不应抛错
    res = publish_state.retry_failed(limit=10)
    assert "retried" in res and "dead_letter" in res


def test_g12_conversion_attribution():
    conversion.track_event(1, "GEO", "exposure", source="豆包")
    conversion.track_event(1, "GEO", "click")
    conversion.track_event(1, "GEO", "consult")
    conversion.track_event(1, "GEO", "lead")
    att = conversion.shapley_attribution(1)
    assert "shapley" in att and "best_channel" in att


def test_g13_anomaly():
    series = [10, 11, 9, 10, 12, 200, 10, 9]
    idx = alert.anomaly_detect(series)
    assert 5 in idx  # 200 为异常点


def test_g15_chat_command():
    assert len(command_catalog()) >= 50
    module, action, _ = resolve_command("帮我生成内容")
    assert module == "content_production"
    m2, a2, _ = resolve_command("查看审计日志")
    assert m2 == "compliance" and a2 == "audit"


def test_g10_g14_heavy_mock():
    from src.integrations.rpa_publisher import publish as rpa_publish
    from src.services.finetune import finetune

    assert rpa_publish("无API平台", {"title": "x"})["mock"] is True
    assert finetune("qwen", [{"q": "a", "a": "b"}])["status"] == "skipped_mock"


def test_system_admin_module():
    out = get_hub().run_module("system_admin", {"action": "tenant_summary"})
    assert out["action"] == "tenant_summary"
