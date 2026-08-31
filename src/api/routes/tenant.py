"""商家自助门户接口（P8-B/①）：商家/子账号登录后查看自身配额用量、管理子账号。

按当前登录用户的 merchant_id 过滤数据（tenant 级隔离），实现「用户可登录的
完善管理操作系统」中的商家自服务视图。
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel

from ...core.db.engine import SessionLocal
from ...core.db.models import Merchant, MerchantUser, PublishAccount, UserAccount
from .deps import require
from ...services import package_limits as pl

router = APIRouter(prefix="/api/v1/tenant", tags=["商家门户"])


class SubAccountIn(BaseModel):
    username: str
    password: str
    phone: str = ""


def _current_merchant_id(user: Dict[str, Any]) -> int:
    """从登录态解析当前商家 id（超管/运营可传 ?merchant_id 预览，演示从 token 取）。"""
    username = user.get("u") or user.get("username") or ""
    mid = user.get("merchant_id") or user.get("t")
    if mid:
        return int(mid)
    with SessionLocal() as s:
        u = s.query(UserAccount).filter_by(username=username).first()
        if u and u.merchant_id:
            return u.merchant_id
    raise HTTPException(status_code=403, detail="当前账号未关联商家")


@router.get("/overview", summary="商家概览：配额用量 + 子账号列表")
def overview(user: Dict[str, Any] = require("merchant:own")):
    merchant_id = _current_merchant_id(user)
    limits = pl.get_limits(merchant_id)
    sub_ok, sub_lim, sub_used = pl.check_subaccount(merchant_id)
    kb_ok, kb_lim, kb_used = pl.check_kb(merchant_id)
    platform_used = 0
    merchant_name = ""
    try:
        with SessionLocal() as s:
            m = s.get(Merchant, merchant_id)
            merchant_name = m.name if m else ""
            platform_used = s.query(PublishAccount).filter(
                PublishAccount.merchant_id == merchant_id,
                PublishAccount.status == "bound",
            ).count()
            subs = [
                {"id": x.id, "username": x.username, "role": x.role, "status": x.status}
                for x in s.query(MerchantUser).filter(MerchantUser.merchant_id == merchant_id).all()
            ]
    except Exception:
        subs = []
    return {
        "merchant_id": merchant_id,
        "merchant_name": merchant_name,
        "limits": limits,
        "usage": {
            "subaccount": {"used": sub_used, "limit": sub_lim, "ok": sub_ok},
            "platform_account": {"used": platform_used, "limit": limits["platform_account"], "ok": platform_used < limits["platform_account"]},
            "kb_mb": {"used": kb_used, "limit": kb_lim, "ok": kb_ok},
            "geo_freq": limits["geo_freq"],
        },
        "subaccounts": subs,
    }


@router.post("/subaccounts", summary="新增子账号（受套餐子账号数约束）")
def add_subaccount(req: SubAccountIn, user: Dict[str, Any] = require("merchant:own")):
    merchant_id = _current_merchant_id(user)
    ok, lim, used = pl.check_subaccount(merchant_id)
    if not ok:
        # -1 表示已达套餐上限（与 package_limits 约定一致）
        return {"ok": False, "code": -1, "message": f"子账号已达上限（{used}/{lim}），请升级套餐", "limit": lim}
    with SessionLocal() as s:
        if s.query(MerchantUser).filter_by(username=req.username).first():
            raise HTTPException(status_code=409, detail="子账号用户名已存在")
        sub = MerchantUser(
            merchant_id=merchant_id, username=req.username,
            password=req.password, phone=req.phone, role="merchant_sub",
        )
        s.add(sub)
        # 同步创建可登录的 UserAccount（角色 merchant，归属同一商家）
        if not s.query(UserAccount).filter_by(username=req.username).first():
            s.add(UserAccount(
                username=req.username, password=req.password,
                role="merchant", merchant_id=merchant_id,
            ))
        s.commit()
    return {"ok": True, "message": "子账号已创建", "limit": lim}
