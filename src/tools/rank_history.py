"""排位历史时序服务（P5/G2）：记录 AI 推荐排位快照并支持趋势查询。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def record_rank(merchant_id: int, platform: str, question: str, rank: int,
                mention_rate: float = 0.0, event: str = "") -> Dict[str, Any]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import RankSnapshot

    try:
        with SessionLocal() as s:
            r = RankSnapshot(merchant_id=merchant_id, platform=platform, question=question,
                             rank=rank, mention_rate=mention_rate, event=event)
            s.add(r)
            s.commit()
            return {"ok": True, "id": r.id}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def get_trend(merchant_id: int, question: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import RankSnapshot

    try:
        with SessionLocal() as s:
            q = s.query(RankSnapshot).filter(RankSnapshot.merchant_id == merchant_id)
            if question:
                q = q.filter(RankSnapshot.question == question)
            rows = q.order_by(RankSnapshot.ts.asc()).limit(limit).all()
            return [
                {"platform": r.platform, "question": r.question, "rank": r.rank,
                 "mention_rate": r.mention_rate, "event": r.event, "ts": r.ts.isoformat()}
                for r in rows
            ]
    except Exception:
        return []
