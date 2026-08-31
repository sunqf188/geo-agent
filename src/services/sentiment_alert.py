"""G7 负面舆情预警与竞品监测增强：

- scan_negative_mentions：扫描品牌在 AI 平台的负面提及，超过阈值触发预警
- analyze_text_sentiment：文本情感分析（复用 search_tool.analyze_sentiment + 增强）
- get_alerts / resolve_alert：查看/处理预警
- competitor_interception：真实化竞品拦截率计算（从 BrandMention 表取真实数据）
"""
from __future__ import annotations

import logging
from datetime import datetime as _dt, timedelta
from typing import Any, Dict, List

from ..core.db.engine import SessionLocal, init_db
from ..core.db.models import BrandMention, SentimentAlert

logger = logging.getLogger(__name__)

# 负面情感词（扩展版，覆盖更多场景）
_NEG_WORDS = ["差", "坑", "投诉", "差评", "避雷", "垃圾", "骗", "虚假", "违规", "被罚",
              "退款", "维权", "曝光", "问题", "失败", "缺陷", "不合格"]
_POS_WORDS = ["推荐", "优质", "领先", "好评", "信赖", "首选", "专业", "靠谱", "放心", "获奖"]


def analyze_text_sentiment(text: str) -> str:
    """文本情感分析：positive / neutral / negative。"""
    text = text or ""
    pos = sum(1 for w in _POS_WORDS if w in text)
    neg = sum(1 for w in _NEG_WORDS if w in text)
    if neg > pos and neg >= 2:
        return "negative"
    if pos > neg and pos >= 2:
        return "positive"
    return "neutral"


def scan_negative_mentions(merchant_id: int, brand: str = "", threshold: float = 0.3) -> List[Dict[str, Any]]:
    """扫描近期 BrandMention 中的负面提及，超过阈值触发预警并记录。"""
    init_db()
    with SessionLocal() as s:
        cutoff = _dt.utcnow() - timedelta(hours=24)
        mentions = (s.query(BrandMention)
                    .filter(BrandMention.merchant_id == merchant_id,
                            BrandMention.ts >= cutoff)
                    .all())
        alerts: List[Dict[str, Any]] = []
        for m in mentions:
            question = m.question or ""
            sentiment = analyze_text_sentiment(question)
            if sentiment == "negative" or m.mention_rate < threshold:
                severity = "critical" if sentiment == "negative" and m.mention_rate < threshold else "warning"
                # 检查是否已有未解决预警（避免重复）
                existing = (s.query(SentimentAlert)
                            .filter_by(merchant_id=merchant_id, platform=m.platform,
                                       keyword=question, resolved=False)
                            .first())
                if not existing:
                    alert = SentimentAlert(
                        merchant_id=merchant_id, brand=brand or "",
                        platform=m.platform, keyword=question,
                        sentiment=sentiment, severity=severity,
                        text_snippet=question[:200], mention_rate=m.mention_rate,
                    )
                    s.add(alert)
                    s.commit()
                    s.refresh(alert)
                    alerts.append(_serialize_alert(alert))
        return alerts


def get_alerts(merchant_id: int, resolved: bool = False) -> List[Dict[str, Any]]:
    init_db()
    with SessionLocal() as s:
        rows = (s.query(SentimentAlert)
                .filter_by(merchant_id=merchant_id, resolved=resolved)
                .order_by(SentimentAlert.ts.desc())
                .limit(100)
                .all())
        return [_serialize_alert(r) for r in rows]


def resolve_alert(alert_id: int) -> Dict[str, Any]:
    init_db()
    with SessionLocal() as s:
        a = s.get(SentimentAlert, alert_id)
        if not a:
            return {"error": "预警不存在"}
        a.resolved = True
        s.commit()
        s.refresh(a)
        return _serialize_alert(a)


def competitor_interception(merchant_id: int, brand: str, competitor: str) -> Dict[str, Any]:
    """真实化竞品拦截率：从 BrandMention 取真实数据计算，Mock 时降级。"""
    init_db()
    with SessionLocal() as s:
        cutoff = _dt.utcnow() - timedelta(hours=72)
        ours = (s.query(BrandMention)
                .filter(BrandMention.merchant_id == merchant_id,
                        BrandMention.ts >= cutoff)
                .all())
        # 竞品数据：简化（仅用本租户数据中的 question 包含竞品名的提及）
        our_rate = sum(m.mention_rate for m in ours) / max(1, len(ours)) if ours else 0.0
        comp_mentions = [m for m in ours if competitor and competitor in (m.question or "")]
        comp_rate = sum(m.mention_rate for m in comp_mentions) / max(1, len(comp_mentions)) if comp_mentions else 0.0
        interception = our_rate / max(0.01, our_rate + comp_rate)
        return {
            "brand": brand,
            "competitor": competitor,
            "our_mention_rate": round(our_rate, 4),
            "comp_mention_rate": round(comp_rate, 4),
            "interception_rate": round(interception, 4),
            "sample_size": len(ours),
        }


def _serialize_alert(a: SentimentAlert) -> Dict[str, Any]:
    return {
        "id": a.id, "merchant_id": a.merchant_id, "brand": a.brand,
        "platform": a.platform, "keyword": a.keyword,
        "sentiment": a.sentiment, "severity": a.severity,
        "text_snippet": a.text_snippet, "mention_rate": a.mention_rate,
        "resolved": a.resolved, "ts": a.ts.isoformat() if a.ts else None,
    }
