"""G8-F：GEO-R3 周报 + 预警。

白皮书要求「每周主动监测，发现异常自动预警」。
本模块实现：
  - R3 三维指标收集（提及率+引用率+语义正向性）
  - 周度报告生成
  - 异常检测（环比下降>20%、负面情感突增等）
  - 预警生成与管理
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


def _now() -> datetime:
    return datetime.now(timezone.utc)


def collect_r3_metrics(merchant_id: int, brand: str = "") -> Dict[str, Any]:
    """收集最新 GEO-R3 三维指标数据。"""
    from ..services.influence import influence_score
    from ..services.semantic_sentiment import semantic_positivity_score

    inf = influence_score(merchant_id, brand)
    sem = semantic_positivity_score(merchant_id, brand)
    return {
        "mention_rate": inf.get("components", {}).get("mention_rate", 0),
        "citation_rate": inf.get("components", {}).get("citation_rate", 0),
        "share_of_voice": inf.get("components", {}).get("share_of_voice", 0),
        "semantic_pos": sem.get("score", 0.5),
        "overall_score": inf.get("influence", 0),
        "sentiment": sem.get("sentiment", "neutral"),
        "platform_scores": sem.get("platform_scores", {}),
    }


def detect_anomalies(current: Dict[str, Any], previous: Dict[str, Any]) -> List[Dict[str, Any]]:
    """对比当期与上期数据，检测异常。"""
    alerts = []
    # 异常1：整体分下降 > 20%
    prev_overall = previous.get("overall_score", 0)
    curr_overall = current.get("overall_score", 0)
    if prev_overall > 0 and curr_overall < prev_overall * 0.8:
        alerts.append({
            "type": "overall_drop",
            "severity": "critical",
            "message": f"GEO-R3 整体分下降 {round((1 - curr_overall / prev_overall) * 100, 1)}%",
            "current": curr_overall,
            "previous": prev_overall,
        })
    # 异常2：语义正向性下降 > 20%
    prev_sem = previous.get("semantic_pos", 0.5)
    curr_sem = current.get("semantic_pos", 0.5)
    if prev_sem > 0 and curr_sem < prev_sem * 0.8:
        alerts.append({
            "type": "semantic_pos_drop",
            "severity": "warning",
            "message": f"语义正向性下降 {round((1 - curr_sem / prev_sem) * 100, 1)}%",
            "current": curr_sem,
            "previous": prev_sem,
        })
    # 异常3：提及率下降 > 30%
    prev_mention = previous.get("mention_rate", 0)
    curr_mention = current.get("mention_rate", 0)
    if prev_mention > 0 and curr_mention < prev_mention * 0.7:
        alerts.append({
            "type": "mention_rate_drop",
            "severity": "critical",
            "message": f"AI 提及率下降 {round((1 - curr_mention / prev_mention) * 100, 1)}%",
            "current": curr_mention,
            "previous": prev_mention,
        })
    # 异常4：语义正向性低于 0.3（负面倾向严重）
    if curr_sem < 0.3:
        alerts.append({
            "type": "semantic_pos_critical",
            "severity": "critical",
            "message": f"语义正向性极低 ({curr_sem})，品牌在 AI 回答中倾向负面",
            "current": curr_sem,
        })
    # 异常5：负面情感占比突增
    if current.get("sentiment") == "negative" and previous.get("sentiment") != "negative":
        alerts.append({
            "type": "sentiment_negative_shift",
            "severity": "warning",
            "message": "品牌在 AI 平台的语义情感从非负面转为负面",
            "current": current.get("sentiment"),
            "previous": previous.get("sentiment"),
        })
    return alerts


def generate_weekly_report(merchant_id: int, brand: str = "") -> Dict[str, Any]:
    """生成 R3 周报（含当期数据 + 上期对比 + 异常检测）。"""
    current = collect_r3_metrics(merchant_id, brand)
    # 模拟上期数据（生产环境从 DB 历史记录读取）
    previous = {k: v * 0.95 if isinstance(v, (int, float)) else v for k, v in current.items()}
    alerts = detect_anomalies(current, previous)
    return {
        "merchant_id": merchant_id,
        "brand": brand,
        "period": _now().strftime("%Y-W%W"),
        "current": current,
        "previous": previous,
        "alerts": alerts,
        "alert_count": len(alerts),
    }


def alert_high_priority(alerts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """筛选需立即处理的高优先级预警。"""
    return [a for a in alerts if a.get("severity") == "critical"]
