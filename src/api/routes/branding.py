"""M1 中台：OEM 贴牌配置接口。"""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.config import settings
from ...services import branding as svc
from .deps import require

router = APIRouter(prefix="/api/v1/branding", tags=["品牌贴牌"])


class BrandingIn(BaseModel):
    tenant_id: int = Field(..., description="租户ID")
    logo: str = Field("", description="Logo 地址")
    domain: str = Field("", description="自定义域名")
    brand_name: str = Field("", description="品牌名称")
    contract_template: str = Field("", description="合同模板")


@router.post("/set", summary="设置 OEM 贴牌配置")
def set_branding(payload: BrandingIn, _: str = require("tenant:manage")):
    out = svc.set_branding(payload.tenant_id, payload.model_dump(exclude={"tenant_id"}))
    return {"ok": True, "branding": out}


@router.get("/get", summary="获取 OEM 贴牌配置")
def get_branding(tenant_id: int, user: dict = require("merchant:manage")):
    eff_tenant = user.get("tenant_id") if settings.require_auth else tenant_id
    return {"tenant_id": eff_tenant, "branding": svc.get_branding(eff_tenant)}


@router.get("/by-host", summary="按访问域名解析对应租户贴牌（OEM 二级域名/隐藏底层品牌）")
def by_host(request: Request):
    host = (request.headers.get("host") or "").split(":")[0]
    slug = host.split(".")[0] if host else ""
    b = svc.get_branding_by_slug(slug) or dict(svc.DEFAULT_SUPPORT)
    return {"slug": slug, "branding": b}
