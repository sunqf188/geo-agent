"""GEO 转化链路埋点接口（P5/G12）。"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel

from .deps import require, dashboard_scope, campaign_scope

router = APIRouter(prefix="/api/v1/track", tags=["转化埋点"])


class EventIn(BaseModel):
    merchant_id: int = 0
    channel: str
    stage: str  # exposure/click/consult/lead
    source: str = ""
    utm: str = ""


@router.post("/event", summary="上报转化链路事件")
def track_event(e: EventIn, mid: int = Depends(campaign_scope)):
    from ...services.conversion import track_event

    return track_event(mid, e.channel, e.stage, e.source, e.utm)


@router.get("/attribution", summary="获取 Shapley 多触点归因")
def attribution(merchant_id: int = Depends(dashboard_scope)):
    from ...services.conversion import shapley_attribution

    return shapley_attribution(merchant_id)
