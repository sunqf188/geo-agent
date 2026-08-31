"""动态路由接口（G6）：复杂度预览 + 阈值设置（运行时）。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body
from pydantic import BaseModel

from ...core.config import settings
from .deps import require

router = APIRouter(prefix="/api/v1/model-router", tags=["动态路由"])


class PreviewIn(BaseModel):
    task: Dict[str, Any] = {}
    module_key: str = ""
    small_role: str = "classification"


class ThresholdIn(BaseModel):
    threshold: float


@router.post("/preview", summary="任务复杂度与路由预览")
def preview(c: PreviewIn, _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.model_router import preview as _preview

    return _preview(c.task, module_key=c.module_key or None, small_role=c.small_role)


@router.put("/threshold", summary="设置动态路由复杂度阈值（运行时）")
def set_threshold(c: ThresholdIn, _: str = require("dashboard:view")) -> Dict[str, Any]:
    settings.dynamic_route_threshold = max(0.0, min(1.0, float(c.threshold)))
    return {"threshold": settings.dynamic_route_threshold}
