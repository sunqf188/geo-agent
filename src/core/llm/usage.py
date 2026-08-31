"""模型调用用量记录（成本/配额统计，best-effort 不阻塞主流程）。"""
from __future__ import annotations

from typing import Optional


def record(provider: str, model: str = "", tokens: int = 0) -> None:
    """记录一次模型调用（供应商/模型/估算 token 数）。失败静默忽略。"""
    try:
        from ..db.engine import SessionLocal, init_db
        from ..db.models import ModelUsage

        init_db()
        with SessionLocal() as s:
            s.add(ModelUsage(provider=str(provider), model=str(model), tokens=int(tokens)))
            s.commit()
    except Exception:  # pragma: no cover - 用量统计不应影响主链路
        pass


def totals() -> list[dict]:
    """按供应商聚合调用次数与 token。"""
    try:
        from ..db.engine import SessionLocal
        from ..db.models import ModelUsage
        from sqlalchemy import func

        with SessionLocal() as s:
            rows = (
                s.query(ModelUsage.provider, func.count(), func.coalesce(func.sum(ModelUsage.tokens), 0))
                .group_by(ModelUsage.provider)
                .all()
            )
            return [{"provider": p, "calls": c, "tokens": t} for p, c, t in rows]
    except Exception:
        return []
