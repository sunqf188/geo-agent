"""操作审计日志接口（P9-C3）：只读查询关键操作记录。"""
from __future__ import annotations

from fastapi import APIRouter, Query

from .deps import require

router = APIRouter(prefix="/api/v1/audit", tags=["操作审计"])


@router.get("/logs", summary="审计日志列表")
def audit_logs(_: str = require("audit:view"), limit: int = Query(50), action: str = Query("")):
    from ...services.audit import list_audit

    return {"logs": list_audit(limit=limit, action=action or None)}
