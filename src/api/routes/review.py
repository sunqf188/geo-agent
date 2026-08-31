"""审核层接口（G5 抗幻觉 / E-E-A-T 复核）：对任意文本做事实性与权威性复核。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/review", tags=["审核层/E-E-A-T"])


class ReviewIn(BaseModel):
    text: str
    sources: Optional[List[str]] = None
    module_key: Optional[str] = None


@router.post("", summary="E-E-A-T / 抗幻觉事实性复核")
def review(c: ReviewIn, _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.review import review_factual

    return review_factual(c.text, sources=c.sources, module_key=c.module_key)
