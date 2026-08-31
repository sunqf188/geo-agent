"""关键词挖掘报表（P7-F/4.1.1）：拓词 + 搜索量/竞争度/推荐指数 + Excel 导出。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..core.graph.state import GeoState
from ..agents.keyword_expansion_agent import KeywordExpansionAgent


def build_report(seed: str, industry: str = "", city: str = "", geo_scope: str = "") -> Dict[str, Any]:
    st: GeoState = {
        "task_id": "kw_report",
        "business": {"name": seed, "industry": industry, "city": city, "geo_scope": geo_scope},
        "messages": [],
        "seed_keyword": seed,
    }
    try:
        KeywordExpansionAgent().run(st)
    except Exception:
        pass
    ek = st.get("expanded_keywords", {}) or {}
    flat: List[Dict[str, Any]] = []
    for tier, items in ek.items():
        if tier == "total":
            continue
        for it in items:
            flat.append({
                "tier": tier,
                "keyword": it.get("question", ""),
                "competition": it.get("competition", ""),
                "volume": it.get("volume", 0),
                "recommend_index": it.get("recommend_index", 0),
            })
    return {"total": ek.get("total", len(flat)), "keywords": flat}


def export_report(seed: str, industry: str = "", city: str = "", geo_scope: str = "") -> Dict[str, Any]:
    from .export import export_rows

    rep = build_report(seed, industry, city, geo_scope)
    out = export_rows(rep["keywords"], "keywords")
    return {"total": rep["total"], "file": out}
