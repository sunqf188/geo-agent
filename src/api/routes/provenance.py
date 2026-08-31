"""语义指纹溯源 API（P1-A）：隐性引用记录查询 + 平台级统计/自适应阈值。"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel

from ...core.db.engine import SessionLocal, init_db
from ...core.db.models import CitationMatch
from .deps import require

router = APIRouter(prefix="/api/v1/provenance", tags=["语义指纹溯源"])


@router.get("/matches", summary="品牌隐性引用溯源记录（可追溯）")
def list_matches(platform: str = "", limit: int = 100, _: Dict[str, Any] = require("dashboard:view")) -> List[Dict[str, Any]]:
    init_db()
    with SessionLocal() as s:
        q = s.query(CitationMatch)
        if platform:
            q = q.filter_by(platform=platform)
        rows = q.order_by(CitationMatch.id.desc()).limit(limit).all()
        return [
            {
                "id": r.id, "question": r.question, "platform": r.platform, "brand": r.brand,
                "matched_asset": r.matched_asset, "score": r.score, "implicit": r.implicit,
                "threshold": r.threshold, "ts": r.ts.isoformat() if r.ts else None,
            }
            for r in rows
        ]


@router.get("/stats", summary="各平台隐性引用率与自适应阈值")
def stats(_: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    init_db()
    from ...services.provenance import adaptive_threshold, _platform_scores

    with SessionLocal() as s:
        rows = s.query(CitationMatch).all()
    by_platform: Dict[str, List[bool]] = {}
    for r in rows:
        by_platform.setdefault(r.platform, []).append(bool(r.implicit))
    out = {}
    for p, flags in by_platform.items():
        imp = sum(1 for f in flags if f)
        # 自适应阈值优先用累积样本，否则回退已存记录均值
        thr = _platform_scores.get(p)
        out[p] = {
            "samples": len(flags),
            "implicit_count": imp,
            "implicit_rate": round(imp / len(flags), 3) if flags else 0.0,
            "adaptive_threshold": round(adaptive_threshold(p), 4),
        }
    return {"platforms": out, "total": len(rows)}
