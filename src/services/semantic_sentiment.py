"""G8-A：GEO-R3 语义正向性（Semantic Positivity）监测。

白皮书要求 GEO-R3 效能引擎以「AI 提及率 + 引用率 + 语义正向性」三维指标监测。
本模块实现「语义正向性」维度——对 AI 平台回答进行情感分析，量化品牌被提及的正/负/中性倾向。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from ..core.db.engine import SessionLocal
from ..core.db.models import CitationMatch, RankSnapshot


def analyze_ai_answer(answer_text: str, brand: str = "") -> Dict[str, Any]:
    """对单条 AI 回答进行语义正向性分析。

    Returns:
        {sentiment: positive/negative/neutral, score: 0-1, key_phrases: [...]}
    """
    try:
        from ..core.llm.factory import get_llm

        llm = get_llm(role="reasoning")
        system = (
            "你是一个专业的文本情感分析助手。请对以下 AI 平台回答文本进行情感分析，"
            "判断其对提及品牌的整体态度是正面、负面还是中性。"
        )
        user = (
            f"品牌：{brand}\n\n"
            f"AI 回答文本：\n{answer_text[:3000]}\n\n"
            "请返回 JSON 格式：\n"
            '{"sentiment": "positive/negative/neutral", "score": 0.0-1.0, '
            '"key_phrases": ["关键词1", "关键词2"]}\n'
            "score 含义：positive 时 1.0=非常正面, negative 时 1.0=非常负面, neutral 时 0.5。"
        )
        raw = llm.chat(system, user, task="reasoning")
        import json, re
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
    except Exception:
        pass
    # fallback：简单关键词判断
    positive_words = {"优质", "推荐", "专业", "领先", "获奖", "首选", "信赖", "靠谱", "放心", "好评", "首选", "信赖", "靠谱"}
    negative_words = {"差", "坑", "投诉", "差评", "避雷", "垃圾", "骗", "虚假", "违规", "被罚", "退款", "维权", "曝光", "问题", "失败", "缺陷", "不合格"}
    pos = sum(1 for w in positive_words if w in answer_text)
    neg = sum(1 for w in negative_words if w in answer_text)
    if neg > pos:
        return {"sentiment": "negative", "score": min(neg / 5, 1.0), "key_phrases": []}
    elif pos > neg:
        return {"sentiment": "positive", "score": min(pos / 5, 1.0), "key_phrases": []}
    return {"sentiment": "neutral", "score": 0.5, "key_phrases": []}


def semantic_positivity_score(merchant_id: int = 0, brand: str = "") -> Dict[str, Any]:
    """计算品牌在各 AI 平台的语义正向性综合分（0-1）。

    查询 RankSnapshot 和 CitationMatch 中的最近 AI 回答记录，
    对每条回答调用 analyze_ai_answer，加权平均得到正向性分数。
    """
    answers: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            snaps = (
                s.query(RankSnapshot)
                .filter(RankSnapshot.merchant_id == merchant_id)
                .order_by(RankSnapshot.ts.desc())
                .limit(20)
                .all()
            )
            for r in snaps:
                if r.question:
                    answers.append({"platform": r.platform, "text": r.question, "ts": r.ts})
            if brand:
                cms = (
                    s.query(CitationMatch)
                    .filter(CitationMatch.brand == brand)
                    .order_by(CitationMatch.ts.desc())
                    .limit(10)
                    .all()
                )
                for c in cms:
                    if c.matched_asset:
                        answers.append({"platform": c.platform, "text": c.matched_asset, "ts": c.ts})
    except Exception:
        pass

    if not answers:
        return {
            "score": 0.5,
            "sentiment": "neutral",
            "platform_scores": {},
            "analyzed_count": 0,
            "key_phrases": [],
        }

    platform_scores: Dict[str, List[float]] = {}
    all_phrases: List[str] = []
    for item in answers[:15]:
        result = analyze_ai_answer(item["text"], brand)
        p = item.get("platform", "unknown")
        platform_scores.setdefault(p, []).append(result.get("score", 0.5))
        all_phrases.extend(result.get("key_phrases", []))

    avg_scores = {}
    for p, scores in platform_scores.items():
        avg_scores[p] = round(sum(scores) / len(scores), 4) if scores else 0.5

    overall = round(sum(avg_scores.values()) / len(avg_scores), 4) if avg_scores else 0.5
    if overall >= 0.6:
        sentiment = "positive"
    elif overall <= 0.4:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    return {
        "score": overall,
        "sentiment": sentiment,
        "platform_scores": avg_scores,
        "analyzed_count": len(answers[:15]),
        "key_phrases": list(dict.fromkeys(all_phrases))[:10],
    }


def persist_semantic_score(merchant_id: int, brand: str, score_data: Dict[str, Any]) -> None:
    """将语义正向性分析结果持久化到 SemanticScore 表。"""
    try:
        from ..core.db.models import SemanticScore

        with SessionLocal() as s:
            for platform, ps in score_data.get("platform_scores", {}).items():
                s.add(SemanticScore(
                    merchant_id=merchant_id,
                    brand=brand,
                    platform=platform,
                    score=ps,
                    sentiment_label=score_data.get("sentiment", "neutral"),
                    key_phrases=",".join(score_data.get("key_phrases", [])),
                ))
            s.commit()
    except Exception:
        pass
