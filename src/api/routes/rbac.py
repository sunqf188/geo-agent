"""M1 中台：鉴权与 RBAC 接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ...services import rbac
from .deps import get_current_user, require

router = APIRouter(prefix="/api/v1/auth", tags=["鉴权"])


class LoginReq(BaseModel):
    username: str
    password: str
    role: str = ""


class ChangePasswordReq(BaseModel):
    username: str
    old_password: str
    new_password: str


@router.post("/login", summary="登录并获取令牌")
def login(req: LoginReq):
    # P9-C4：暴力破解防护——锁定期间直接拒绝
    from ...services.lockout import is_locked, register_failure, register_success
    from ...services.audit import record_audit

    locked, remain = is_locked(req.username)
    if locked:
        raise HTTPException(status_code=423, detail=f"账号已锁定，请 {remain} 秒后重试")
    try:
        res = rbac.login_full(req.username, req.password, req.role or None)
    except ValueError as e:
        register_failure(req.username)
        record_audit(None, "login_failed", f"user={req.username} ip=client")
        raise HTTPException(status_code=401, detail=str(e)) from e
    register_success(req.username)
    record_audit(None, "login_success", f"user={req.username}")
    if res["must_change_password"]:
        return {"must_change_password": True, "message": "首次登录请修改密码"}
    payload = rbac.verify_token(res["token"])
    return {"token": res["token"], "role": payload["r"], "tenant_id": payload.get("t")}


@router.post("/change-password", summary="修改密码（首次强制改密/自助）")
def change_password(req: ChangePasswordReq):
    try:
        rbac.change_password(req.username, req.old_password, req.new_password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    from ...services.audit import record_audit

    record_audit(None, "change_password", f"user={req.username}")
    return {"ok": True, "message": "密码已修改，请重新登录"}


@router.post("/logout", summary="退出登录")
def logout():
    # 令牌为无状态签名，服务端无需记录；保留接口以兼容前端
    return {"ok": True}


@router.get("/me", summary="获取当前用户信息")
def me(user: dict = Depends(get_current_user)):
    return {"username": user["username"], "role": user["role"], "tenant_id": user["tenant_id"]}


@router.get("/permissions", summary="检查动作权限")
def permissions(action: str, user: dict = Depends(get_current_user)):
    return {"action": action, "allowed": rbac.has_permission(user["role"], action)}
