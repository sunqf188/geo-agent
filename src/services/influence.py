"""影响力维度（P1 / 白皮书 2.1 三维归因之「影响力」）：融合品牌提及率、语义隐性引用率、声量份额、语义正向性。

与既有 intent（意图）、sentiment（情感）共同构成「意图-情感-影响力」三维归因，
G8-A 新增语义正向性（semantic_pos）维度，完整覆盖 GEO-R3 效能引擎三维指标。
"""
from __future__ import annotations

from typing import Any, Dict, List


def influence_score(merchant_id: int = 0, brand: str = "") -> Dict[str, Any]:
    """计算品牌影响力综合分（0-1）。

    组件（GEO-R3 四维）：
    - mention：近期排位快照的平均提及率
    - citation：语义指纹溯源的隐性引用率（来自 CitationMatch）
    - share_of_voice：相对竞品的声量份额
    - semantic_pos：语义正向性（G8-A 新增，来自 SemanticScore / LLM 分析）
    """
    from ..core.db.engine import SessionLocal
    from ..core.db.models import CitationMatch, RankSnapshot, SemanticScore
    from ..tools.search_tool import competitor_monitor
    from ..memory.store import get_business

    mention = 0.0
    citation_rate = 0.0
    sov = 0.0
    semantic_pos = 0.5
    try:
        with SessionLocal() as s:
            snaps = s.query(RankSnapshot).filter_by(merchant_id=merchant_id).all()
            mention = sum(r.mention_rate for r in snaps) / len(snaps) if snaps else 0.0
            cms = s.query(CitationMatch).filter_by(brand=brand).all() if brand else s.query(CitationMatch).all()
            if cms:
                citation_rate = sum(1 for c in cms if c.implicit) / len(cms)
            # G8-A：从 SemanticScore 取最新语义正向性均值
            scores = (
                s.query(SemanticScore)
                .filter_by(merchant_id=merchant_id, brand=brand)
                .order_by(SemanticScore.analyzed_at.desc())
                .limit(10)
                .all()
            )
            if scores:
                semantic_pos = sum(sc.score for sc in scores) / len(scores)
        biz = get_business() or {}
        industry = biz.get("industry", "本地生活")
        competitors = biz.get("competitors") or ["竞品A", "竞品B", "竞品C"]
        comp = competitor_monitor(industry, competitors, real=False)
        comp_mention = sum(c.get("ai_mention", 0.0) for c in comp) / len(comp) if comp else 0.0
        sov = mention / (mention + comp_mention + 1e-6)
    except Exception:
        pass

    score = round(0.30 * mention + 0.25 * citation_rate + 0.25 * sov + 0.20 * semantic_pos, 4)
    return {
        "influence": score,
        "components": {
            "mention_rate": round(mention, 4),
            "citation_rate": round(citation_rate, 4),
            "share_of_voice": round(sov, 4),
            "semantic_pos": round(semantic_pos, 4),
        },
    }


def attribution_3d(question: str, merchant_id: int = 0, brand: str = "") -> Dict[str, Any]:
    """三维归因：意图 + 情感 + 影响力。"""
    from ..tools.intent_tool import tag_intent
    from ..tools.search_tool import analyze_sentiment

    return {
        "question": question,
        "intent": tag_intent(question),
        "sentiment": analyze_sentiment(question),
        "influence": influence_score(merchant_id, brand),
    }
