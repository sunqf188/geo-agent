"""模型供应商信息接口。"""
from __future__ import annotations

from fastapi import APIRouter

from ...core.config import settings
from ...core.llm.factory import available_providers
from ..schemas import ModelInfo
from .deps import require

router = APIRouter(prefix="/api/v1/models", tags=["模型"])


@router.get("", response_model=ModelInfo, summary="获取当前模型供应商信息")
def models(_: dict = require("dashboard:view")):
    return ModelInfo(current=settings.provider.value, available=available_providers())
