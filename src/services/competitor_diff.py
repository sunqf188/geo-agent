"""竞品差异化应对内容（P6/N4）：提取竞品话术/卖点，生成我方差异化内容。"""
from __future__ import annotations

from typing import Any, Dict, List


def differentiate(industry: str, competitors: List[str], our_selling: str = "") -> Dict[str, Any]:
    """基于竞品监测结果产出差异化应对内容（真实优先，Mock 回退模板）。"""
    try:
        from ..integrations.monitor import CompetitorRadar

        radar = CompetitorRadar()
        base = radar.scan(industry, competitors)
    except Exception:
        base = []
    # 提取竞品话术/卖点（mock 下为占位）
    points = [b.get("note") or b.get("competitor") for b in base] or [f"{c} 主打通用卖点" for c in competitors]
    content = (
        f"针对【{industry}】竞品 {competitors} 的差异化应对：\n"
        f"- 竞品共性卖点：{'; '.join(points)}\n"
        f"- 我方差异点：{our_selling or '更本地化服务 + 真实案例 + 透明报价'}\n"
        f"- 建议内容角度：突出我方差异点，强化信任背书与地域优势。"
    )
    return {"competitors": competitors, "points": points, "differentiation": content}
