"""G8-B：媒体资源平台 API 接口。"""
from __future__ import annotations

from fastapi import APIRouter, Body
from pydantic import BaseModel, Field
from typing import List

from ...services import media_platform

router = APIRouter(prefix="/api/v1/media", tags=["媒体资源"])


class MediaSearchIn(BaseModel):
    industry: str = ""
    region: str = ""
    budget: float = 0
    tier: str = ""


class MediaEstimateIn(BaseModel):
    outlet_ids: List[str] = Field(default_factory=list)
    word_count: int = 1000


class MediaDistributeIn(BaseModel):
    outlet_ids: List[str] = Field(default_factory=list)
    content: dict = Field(default_factory=dict)
    schedule_at: str = ""


@router.post("/search", summary="搜索媒体目录")
def search_media(p: MediaSearchIn):
    outlets = media_platform.search_outlets(
        industry=p.industry, region=p.region, budget=p.budget, tier=p.tier
    )
    return {"outlets": outlets, "count": len(outlets)}


@router.post("/estimate", summary="批量发稿费用估算")
def estimate_cost(p: MediaEstimateIn):
    outlets = [mid for mid in p.outlet_ids]  # 简化：直接传 outlet 对象
    # 从目录中查询
    all_outlets = media_platform.search_outlets()
    matched = [o for o in all_outlets if o["id"] in p.outlet_ids]
    return media_platform.estimate_cost(matched, p.word_count)


@router.post("/distribute", summary="批量提交分发")
def distribute(p: MediaDistributeIn):
    all_outlets = media_platform.search_outlets()
    matched = [o for o in all_outlets if o["id"] in p.outlet_ids]
    return media_platform.submit_distribution(matched, p.content, p.schedule_at)


@router.get("/status/{task_id}", summary="查询分发状态")
def distribution_status(task_id: str):
    return media_platform.get_distribution_status(task_id)


@router.post("/cancel/{task_id}", summary="取消分发任务")
def cancel_distribution(task_id: str):
    return media_platform.cancel_distribution(task_id)
