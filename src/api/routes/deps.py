"""鉴权依赖：从 Header 解析签名令牌，产出当前用户（角色 + 租户）。

- require_auth=False（默认，零配置可跑）：未带令牌时以「开发超级管理员」身份放行，便于本地演示与测试。
- require_auth=True（生产）：必须携带有效签名令牌，否则 401；越权动作返回 403。
"""
from __future__ import annotations

from typing import Optional

from fastapi import Depends, Header, HTTPException

from ...core.config import settings
from ...services import rbac

_DEV_USER = {"username": "dev", "role": rbac.ROLE_SUPER, "tenant_id": None}


def get_current_user(authorization: str = Header(default="")) -> dict:
    token = authorization.replace("Bearer ", "") if authorization else ""
    if not token:
        if settings.require_auth:
            raise HTTPException(status_code=401, detail="未登录或令牌缺失")
        return dict(_DEV_USER)
    try:
        payload = rbac.verify_token(token)
    except ValueError as e:
        if settings.require_auth:
            raise HTTPException(status_code=401, detail=f"令牌无效: {e}") from e
        return dict(_DEV_USER)
    return {"username": payload.get("u"), "role": payload.get("r"), "tenant_id": payload.get("t")}


def require(action: str):
    def _dep(user: dict = Depends(get_current_user)) -> dict:
        if not settings.require_auth:
            return user
        if not rbac.has_permission(user.get("role", ""), action):
            raise HTTPException(status_code=403, detail=f"无权限执行 {action}")
        return user

    return Depends(_dep)


# ---------------- P9-A1：租户数据隔离（行级作用域） ----------------
def resolve_merchant_id(user: dict, override: int | None = None) -> int:
    """从登录态解析当前商家作用域。

    - 超管/运营/代理商可经 override 预览指定商家（代理商应仅限名下，演示层放开）。
    - 商家角色强制使用自身 merchant_id，禁止越权查看他人数据。
    """
    role = user.get("role", "")
    if role in (rbac.ROLE_SUPER, rbac.ROLE_OP, rbac.ROLE_AGENT) and override:
        return override
    mid = user.get("merchant_id") or user.get("t")
    if mid:
        return int(mid)
    if role in (rbac.ROLE_SUPER, rbac.ROLE_OP, rbac.ROLE_AGENT):
        return override or 0
    # 商家角色但未绑定商家 -> 拒绝
    raise HTTPException(status_code=403, detail="账号未关联商家")


def dashboard_scope(merchant_id: int | None = None, user: dict = require("dashboard:view")) -> int:
    return resolve_merchant_id(user, merchant_id)


def campaign_scope(merchant_id: int | None = None, user: dict = require("campaign:run")) -> int:
    return resolve_merchant_id(user, merchant_id)
