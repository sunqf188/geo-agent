"""操作审计日志服务（P9-C3）：记录关键操作（登录/发布/改密/提现审核等）。

审计写入失败不影响主流程（安全降级）；审计日志为只读查询，供运营追溯。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core.db.engine import SessionLocal
from ..core.db.models import AuditLog


def record_audit(user_id: Optional[int], action: str, detail: str = "",
                 tenant_id: Optional[int] = None) -> None:
    try:
        with SessionLocal() as s:
            s.add(AuditLog(user_id=user_id, action=action, detail=detail))
            s.commit()
    except Exception:
        pass


def list_audit(limit: int = 50, action: Optional[str] = None) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            q = s.query(AuditLog).order_by(AuditLog.ts.desc())
            if action:
                q = q.filter(AuditLog.action == action)
            for r in q.limit(limit).all():
                out.append({
                    "id": r.id, "user_id": r.user_id, "action": r.action,
                    "detail": r.detail, "ts": r.ts.isoformat() if r.ts else None,
                })
    except Exception:
        pass
    return out
