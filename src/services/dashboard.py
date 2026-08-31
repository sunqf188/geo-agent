"""看板数据服务：聚合全链路指标，供实时看板/ROI归因/告警使用。"""
from __future__ import annotations

from typing import Any, Dict, List

from src.core.db.engine import SessionLocal
from src.core.db.models import DashboardMetric
from src.tools.metrics_tool import get_metrics, record_metric


def record_snapshot(merchant_id: int, tenant_id: int | None = None) -> None:
    """将一次运营快照写入时序指标库。"""
    m = get_metrics({"city": "本地"})
    for metric, value in {
        "exposure": m["exposure"],
        "clicks": m["clicks"],
        "consult": m["consult"],
    }.items():
        record_metric(merchant_id, metric, int(value), tenant_id=tenant_id)


def get_dashboard(merchant_id: int) -> Dict[str, Any]:
    from src.tools.metrics_tool import get_recent

    return {
        "summary": get_metrics({"city": "本地"}),
        "recent": get_recent(merchant_id),
        "channels": ["GEO", "短视频", "地图"],
    }


def health_score(merchant_id: int) -> Dict[str, Any]:
    """健康度综合评分（功能⑤）：聚合 可见性/权威性/结构化 三维 + 可执行优化清单。"""
    from src.memory.store import get_business
    from src.tools.geo_diagnostic import diagnose_brand
    from src.tools.metrics_tool import get_metrics

    biz = get_business() or {}
    m = get_metrics({"merchant_id": merchant_id, "city": biz.get("city", "本地")})
    three = diagnose_brand(biz)
    health = int((three["visibility"] + three["authority"] + three["structure"]) / 3)
    checklist = []
    if three["visibility"] < 70:
        checklist.append("补充 FAQ 问答与 h1-h3 结构化标题，提升 AI 可见性")
    if three["authority"] < 70:
        checklist.append("增加权威引用/数据来源，修复广告法敏感词")
    if three["structure"] < 70:
        checklist.append("补充 llms.txt / FAQ JSON-LD 结构化数据")
    if float(m.get("avg_rank", 9)) > 5:
        checklist.append(f"优化品牌词 AI 排名（当前均值 {m.get('avg_rank')}）")
    if not checklist:
        checklist.append("各项健康度良好，建议维持稳定内容更新频率")
    return {
        "merchant_id": merchant_id,
        "health": health,
        "visibility": three["visibility"],
        "authority": three["authority"],
        "structure": three["structure"],
        "avg_rank": m.get("avg_rank"),
        "checklist": checklist,
    }
