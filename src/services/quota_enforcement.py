"""G9-A：配额强制执行层。

白皮书要求「AI 调用配额管控」。当前 consume_quota/charge 函数存在但从未被调用（死代码）。
本模块提供统一的配额检查与扣减入口，供所有 API 路由和 Agent 调用。

使用方式：
  from src.services.quota_enforcement import enforce_quota, check_and_consume
  # 在路由入口处调用
  result = check_and_consume(merchant_id, cost=1)
  if not result["ok"]:
      raise HTTPException(status_code=403, detail=result["reason"])
"""
from __future__ import annotations

from typing import Any, Dict, Optional


def check_and_consume(merchant_id: int, cost: int = 1, action: str = "") -> Dict[str, Any]:
    """检查配额是否充足并扣减。返回 {ok, used, limit, remaining} 或 {ok=False, reason}。

    Args:
        merchant_id: 商家 ID
        cost: 本次消耗配额数（默认1）
        action: 操作标识（用于审计日志）
    """
    from ..core.db.engine import SessionLocal
    from ..core.db.models import Quota

    if merchant_id <= 0:
        return {"ok": True, "used": 0, "limit": 999999, "remaining": 999999, "note": "skip_check"}
    try:
        with SessionLocal() as s:
            q = s.query(Quota).filter(Quota.merchant_id == merchant_id).first()
            if not q:
                q = Quota(merchant_id=merchant_id, used=0, limit=10000)
                s.add(q)
                s.commit()
            if q.used + cost > q.limit:
                return {
                    "ok": False,
                    "reason": f"配额不足：已用 {q.used}/{q.limit}，本次需 {cost}",
                    "used": q.used,
                    "limit": q.limit,
                }
            q.used += cost
            s.commit()
            # 审计日志
            try:
                from ..core.db.models import AuditLog
                s.add(AuditLog(action=f"quota.consume.{action}", detail=f"merchant={merchant_id} cost={cost} used={q.used}"))
                s.commit()
            except Exception:
                pass
            return {"ok": True, "used": q.used, "limit": q.limit, "remaining": q.limit - q.used}
    except Exception as e:
        return {"ok": False, "reason": f"配额系统异常: {e}"}


def check_quota(merchant_id: int) -> Dict[str, Any]:
    """仅检查配额，不扣减。返回 {used, limit, remaining}。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import Quota

    if merchant_id <= 0:
        return {"used": 0, "limit": 999999, "remaining": 999999}
    try:
        with SessionLocal() as s:
            q = s.query(Quota).filter(Quota.merchant_id == merchant_id).first()
            if not q:
                return {"used": 0, "limit": 10000, "remaining": 10000}
            return {"used": q.used, "limit": q.limit, "remaining": q.limit - q.used}
    except Exception:
        return {"used": 0, "limit": 10000, "remaining": 10000}


def refund_quota(merchant_id: int, amount: int = 1, action: str = "") -> Dict[str, Any]:
    """退还未使用的配额（用于任务失败回滚）。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import Quota

    if merchant_id <= 0:
        return {"ok": True}
    try:
        with SessionLocal() as s:
            q = s.query(Quota).filter(Quota.merchant_id == merchant_id).first()
            if q:
                q.used = max(0, q.used - amount)
                s.commit()
            return {"ok": True, "used": q.used if q else 0}
    except Exception:
        return {"ok": False}


def reset_monthly(merchant_id: int, monthly_limit: int = 10000) -> Dict[str, Any]:
    """重置商家月度配额。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import Quota

    try:
        with SessionLocal() as s:
            q = s.query(Quota).filter(Quota.merchant_id == merchant_id).first()
            if not q:
                q = Quota(merchant_id=merchant_id, used=0, limit=monthly_limit)
                s.add(q)
            else:
                q.limit = monthly_limit
                q.used = 0
            s.commit()
            return {"merchant_id": merchant_id, "limit": q.limit, "used": q.used}
    except Exception as e:
        return {"error": str(e)}
