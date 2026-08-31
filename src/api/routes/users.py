"""用户管理 API（P3/T3.1）：注册 / 列表 / 详情 / 禁用 / 改角色。

密码使用 pbkdf2 哈希存储（与 RBAC 一致），并以 dev 模式兼容内存令牌登录。
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core.db.engine import SessionLocal, init_db
from ...core.db.models import UserAccount
from ...services import rbac
from .deps import require

router = APIRouter(prefix="/api/v1/users", tags=["用户管理"])


class UserIn(BaseModel):
    username: str
    password: str
    role: str = rbac.ROLE_MERCHANT
    tenant_id: int | None = None


class RoleBody(BaseModel):
    role: str


def _serialize(u: UserAccount) -> Dict[str, Any]:
    return {
        "id": u.id,
        "username": u.username,
        "role": u.role,
        "tenant_id": u.tenant_id,
        "merchant_id": u.merchant_id,
        "is_active": u.is_active,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


@router.post("", summary="注册用户")
def register(req: UserIn, _: Dict[str, Any] = require("user:manage")) -> Dict[str, Any]:
    if req.role not in rbac.ROLES:
        raise HTTPException(status_code=400, detail=f"非法角色: {req.role}")
    init_db()
    with SessionLocal() as s:
        if s.query(UserAccount).filter_by(username=req.username).first():
            raise HTTPException(status_code=409, detail="用户名已存在")
        u = UserAccount(
            username=req.username,
            password=rbac.hash_password(req.password),
            role=req.role,
            tenant_id=req.tenant_id,
        )
        s.add(u)
        s.commit()
        s.refresh(u)
        rbac.register_user(req.username, req.password, req.role)  # 兼容令牌登录
        return _serialize(u)


@router.get("", summary="用户列表")
def list_users(_: Dict[str, Any] = require("user:manage")) -> List[Dict[str, Any]]:
    init_db()
    with SessionLocal() as s:
        return [_serialize(u) for u in s.query(UserAccount).all()]


@router.get("/{user_id}", summary="用户详情")
def get_user(user_id: int, _: Dict[str, Any] = require("user:manage")) -> Dict[str, Any]:
    init_db()
    with SessionLocal() as s:
        u = s.get(UserAccount, user_id)
        if not u:
            raise HTTPException(status_code=404, detail="用户不存在")
        return _serialize(u)


@router.post("/{user_id}/disable", summary="禁用/启用用户")
def disable_user(user_id: int, body: Dict[str, bool] = {"active": False}, _: Dict[str, Any] = require("user:manage")) -> Dict[str, Any]:
    active = body.get("active", False)
    init_db()
    with SessionLocal() as s:
        u = s.get(UserAccount, user_id)
        if not u:
            raise HTTPException(status_code=404, detail="用户不存在")
        u.is_active = active
        s.commit()
        return _serialize(u)


@router.post("/{user_id}/role", summary="修改用户角色")
def set_role(user_id: int, body: RoleBody, _: Dict[str, Any] = require("user:manage")) -> Dict[str, Any]:
    if body.role not in rbac.ROLES:
        raise HTTPException(status_code=400, detail=f"非法角色: {body.role}")
    init_db()
    with SessionLocal() as s:
        u = s.get(UserAccount, user_id)
        if not u:
            raise HTTPException(status_code=404, detail="用户不存在")
        u.role = body.role
        s.commit()
        return _serialize(u)
