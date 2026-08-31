"""运营数据聚合服务（P9-D 数据可视化与运营）。

聚合全链路指标为运营看板所需结构：转化漏斗、趋势时序、渠道分布、TOP 内容。
所有 DB 读取均安全降级：无数据时回退到 metrics_tool 基线，保证看板不空白。
"""
from __future__ import annotations

from typing import Any, Dict, List

from ..core.db.engine import SessionLocal
from ..core.db.models import DashboardMetric, DistributionTask
from ..tools.metrics_tool import get_metrics


def _aggregate_daily(merchant_id: int) -> Dict[str, Dict[str, int]]:
    """按日聚合 DashboardMetric 为 {day: {exposure,clicks,consult,convert}}。"""
    by_day: Dict[str, Dict[str, int]] = {}
    try:
        with SessionLocal() as s:
            rows = (
                s.query(DashboardMetric)
                .filter(DashboardMetric.merchant_id == merchant_id)
                .all()
            )
            for r in rows:
                d = by_day.setdefault(r.day or "unknown", {
                    "exposure": 0, "clicks": 0, "consult": 0, "convert": 0,
                })
                if r.metric in d:
                    d[r.metric] += r.value
    except Exception:
        pass
    return by_day


def get_ops_dashboard(merchant_id: int, tenant_id: int | None = None) -> Dict[str, Any]:
    summary = get_metrics({"merchant_id": merchant_id})
    exposure = int(summary.get("exposure", 0) or 0)
    clicks = int(summary.get("clicks", 0) or 0)
    consult = int(summary.get("consult", 0) or 0)

    by_day = _aggregate_daily(merchant_id)
    days = sorted(by_day.keys())
    trend = {
        "days": days,
        "exposure": [by_day[d]["exposure"] for d in days],
        "clicks": [by_day[d]["clicks"] for d in days],
        "consult": [by_day[d]["consult"] for d in days],
        "convert": [by_day[d]["convert"] for d in days],
    }

    # 漏斗：曝光→点击→咨询→转化（无转化明细时按比例估算）
    convert = by_day[days[-1]]["convert"] if days else 0
    if not convert and consult:
        convert = max(0, consult // 5)
    funnel = [
        {"stage": "曝光", "value": exposure},
        {"stage": "点击", "value": clicks},
        {"stage": "咨询", "value": consult},
        {"stage": "转化", "value": convert},
    ]

    top_content = _top_content(merchant_id)

    return {
        "merchant_id": merchant_id,
        "summary": summary,
        "funnel": funnel,
        "trend": trend,
        "channel_breakdown": summary.get("channel_breakdown", {}),
        "top_content": top_content,
    }


def _top_content(merchant_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            rows = (
                s.query(DistributionTask)
                .filter(DistributionTask.merchant_id == merchant_id)
                .order_by(DistributionTask.id.desc())
                .limit(limit)
                .all()
            )
            for r in rows:
                out.append({
                    "id": r.id, "platform": r.platform, "status": r.status,
                    "content": (r.content or "")[:120],
                })
    except Exception:
        pass
    return out


def export_metrics(merchant_id: int, fmt: str = "csv") -> Any:
    """导出运营指标：csv 返回字符串，json 返回 dict。"""
    by_day = _aggregate_daily(merchant_id)
    rows = []
    for day in sorted(by_day.keys()):
        d = by_day[day]
        rows.append({
            "day": day,
            "exposure": d["exposure"], "clicks": d["clicks"],
            "consult": d["consult"], "convert": d["convert"],
        })
    if not rows:
        # 无时序数据时用 summary 基线构造一行
        summary = get_metrics({"merchant_id": merchant_id})
        rows.append({
            "day": "baseline",
            "exposure": summary.get("exposure", 0), "clicks": summary.get("clicks", 0),
            "consult": summary.get("consult", 0), "convert": 0,
        })
    if fmt == "json":
        return rows
    lines = ["day,exposure,clicks,consult,convert"]
    for r in rows:
        lines.append(f"{r['day']},{r['exposure']},{r['clicks']},{r['consult']},{r['convert']}")
    return "\n".join(lines)
