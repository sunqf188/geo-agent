"""子账号与配额服务（P6/N8）：代理商/商家开通子账号并管控其 AI 配额。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core.db.engine import SessionLocal
from ..core.db.models import MerchantUser


def create_subaccount(merchant_id: int, username: str, role: str = "operator",
                      quota_limit: int = 1000) -> int:
    from .package_limits import check_subaccount

    ok, lim, used = check_subaccount(merchant_id)
    if not ok:
        # 返回 -1 表示超过套餐子账号上限
        return -1
    with SessionLocal() as s:
        u = MerchantUser(merchant_id=merchant_id, username=username, role=role, quota_limit=quota_limit)
        s.add(u)
        s.commit()
        return u.id


def list_subaccounts(merchant_id: int = 0) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    with SessionLocal() as s:
        rows = s.query(MerchantUser).filter(MerchantUser.merchant_id == merchant_id).all()
        for r in rows:
            out.append({"id": r.id, "username": r.username, "role": r.role,
                        "quota_limit": r.quota_limit, "status": r.status})
    return out


def enforce_quota(subaccount_id: int, cost: int = 1) -> Dict[str, Any]:
    """子账号配额校验：仅做上限检查（共享商家 Quota 已在 billing 扣减）。"""
    with SessionLocal() as s:
        u = s.get(MerchantUser, subaccount_id)
        if not u:
            return {"ok": False, "reason": "子账号不存在"}
        if u.status != "active":
            return {"ok": False, "reason": "子账号已停用"}
        if u.quota_limit < cost:
            return {"ok": False, "reason": "子账号额度不足"}
        return {"ok": True, "subaccount": u.username}
