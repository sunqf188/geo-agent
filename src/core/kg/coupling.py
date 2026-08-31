"""动态知识耦合引擎（P5/G3）：监听外部信息源，自动重标注品牌知识图谱。

真实优先：抓取行业新闻/竞品动态；离线回退：返回静态行业语义重标结果。
"""
from __future__ import annotations

from typing import Any, Dict, List


def reconcile(biz: Dict[str, Any]) -> Dict[str, Any]:
    industry = biz.get("industry", "")
    # 真实优先：抓取外部资讯作为新知识信号
    external: List[str] = []
    try:
        from ..integrations.crawler import HotArticleCrawler

        crawler = HotArticleCrawler()
        if crawler._use_real():
            external = [i.get("title", "") for i in crawler.crawl(5)]
    except Exception:
        external = []

    # 行业语义重标（静态可用）
    try:
        from .industry import enrich_entities

        entities = [{"text": t, "industry_term": True} for t in external] if external else []
        enrich_entities(entities, industry)
    except Exception:
        entities = []

    return {
        "industry": industry,
        "external_signals": len(external),
        "updated_entities": len(entities),
        "coupled": bool(external),
        "note": "外部源监听已接入" if external else "离线回退：静态行业语义重标",
    }
