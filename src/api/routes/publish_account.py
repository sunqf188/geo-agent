"""平台账号绑定接口（P6/N2 + G8-C OAuth 2.0 真实流程）。"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel

from .deps import require, dashboard_scope, campaign_scope

router = APIRouter(prefix="/api/v1/publish/account", tags=["分发账号"])


class AccountIn(BaseModel):
    merchant_id: int = 0
    platform: str
    account: str = ""
    oauth_code: str = ""  # OAuth 授权码（真实环境换取 token）


@router.get("/authorize/{platform}", summary="获取 OAuth 授权跳转 URL")
def authorize(platform: str, state: str = ""):
    """G8-C：重定向到平台 OAuth 授权页。"""
    from ...services.oauth_service import get_authorization_url
    return get_authorization_url(platform, state=state)


@router.post("/callback", summary="OAuth 回调：用授权码换取 token")
def oauth_callback(platform: str = Body(...), code: str = Body(...), state: str = Body("")):
    """G8-C：OAuth 2.0 授权码换取 access_token + refresh_token。"""
    from ...services.oauth_service import exchange_code
    return exchange_code(platform, code, state=state)


@router.post("/bind", summary="绑定平台账号（OAuth 占位，每平台≤3）")
def bind(a: AccountIn, mid: int = Depends(campaign_scope)):
    from ...core.db.engine import SessionLocal
    from ...core.db.models import PublishAccount

    # G9-B：套餐层级门控——平台账号数限制
    from ...services.tier_gating import gate_platform_account
    gate = gate_platform_account(mid, a.platform)
    if not gate["allowed"]:
        return {"ok": False, "error": gate["reason"], "tier": gate["tier"]}

    try:
        with SessionLocal() as s:
            bound = s.query(PublishAccount).filter(
                PublishAccount.merchant_id == mid,
                PublishAccount.platform == a.platform,
                PublishAccount.status == "bound",
            ).count()
            if bound >= 3:
                return {"ok": False, "error": f"平台 {a.platform} 最多绑定 3 个账号（已绑 {bound}）"}
            pa = PublishAccount(merchant_id=mid, platform=a.platform, account=a.account, status="bound")
            s.add(pa)
            s.commit()
            return {"ok": True, "id": pa.id, "platform": a.platform, "mock": not a.oauth_code}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@router.post("/refresh/{platform}", summary="刷新 OAuth token")
def refresh_token(platform: str):
    """G8-C：强制刷新指定平台的 access_token。"""
    from ...services.oauth_service import refresh_token as do_refresh
    # 实际场景需要从 DB 读取 refresh_token
    return do_refresh(platform, "")


@router.post("/disconnect/{platform}", summary="断开平台授权")
def disconnect(platform: str):
    """G8-C：撤销 token，断开 OAuth 授权。"""
    from ...services.oauth_service import revoke_token
    return revoke_token(platform, "")


@router.get("/list", summary="已绑定账号")
def list_accounts(merchant_id: int = Depends(dashboard_scope)):
    from ...core.db.engine import SessionLocal
    from ...core.db.models import PublishAccount

    try:
        with SessionLocal() as s:
            rows = s.query(PublishAccount).filter(PublishAccount.merchant_id == merchant_id).all()
            return {"accounts": [{"platform": r.platform, "account": r.account, "status": r.status} for r in rows]}
    except Exception:
        return {"accounts": []}
