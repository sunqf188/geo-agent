"""商家资料 / 业务画像接口（同时落库 Merchant，供看板/分账/代理商管理使用）。"""
from __future__ import annotations

from fastapi import APIRouter

from ...core.db.engine import SessionLocal
from ...core.db.models import Merchant
from ...memory.store import get_business, set_business
from ..schemas import BusinessProfileIn
from .deps import require

router = APIRouter(prefix="/api/v1/business", tags=["商家/业务"])


@router.post("/profile", summary="创建/更新商家业务画像")
def upsert_profile(payload: BusinessProfileIn, user: dict = require("merchant:manage")):
    profile = payload.model_dump()
    tenant_id = user.get("tenant_id")
    if tenant_id:
        profile["tenant_id"] = tenant_id
    with SessionLocal() as s:
        m = s.query(Merchant).filter(Merchant.name == profile["name"]).first()
        if not m:
            m = Merchant(**profile)
            s.add(m)
            s.commit()
            s.refresh(m)
        else:
            for k, v in profile.items():
                if k != "tenant_id" or tenant_id:
                    setattr(m, k, v)
            s.commit()
        profile["merchant_id"] = m.id
    set_business(profile)
    return {"ok": True, "business": profile}


@router.get("/profile", summary="获取当前商家业务画像")
def get_profile(user: dict = require("merchant:manage")):
    return {"business": get_business()}
