"""管理后台接口：模块控制台、模型画像（P2）、用户与权限（P3）占位。"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter

from ...core.dispatch import get_hub
from .deps import require

router = APIRouter(prefix="/api/v1/admin", tags=["管理后台"])


@router.get("/console")
def console(user: Dict[str, Any] = require("dashboard:view")):
    """返回模块控制台：各模块及其可用指令动作模板。"""
    hub = get_hub()
    return {"modules": hub.module_templates()}


@router.post("/auto/run")
def run_auto(user: Dict[str, Any] = require("campaign:run")):
    """手动触发一次全模块自动任务（低优车道）。"""
    return get_hub().run_auto_all()


@router.get("/audit")
def audit(limit: int = 50, user: Dict[str, Any] = require("dashboard:view")):
    """最近指令审计日志（操作留痕）。"""
    from ...core.db.engine import SessionLocal
    from ...core.db.models import AuditLog

    with SessionLocal() as s:
        rows = s.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
        return [
            {"id": r.id, "action": r.action, "detail": r.detail, "ts": r.ts.isoformat() if r.ts else None}
            for r in rows
        ]
