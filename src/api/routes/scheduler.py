"""调度器接口：查看状态、手动触发、启停周期任务。"""
from __future__ import annotations

from fastapi import APIRouter

from ...core.config import settings
from ...core.scheduler import get_scheduler
from .deps import require

router = APIRouter(prefix="/api/v1/scheduler", tags=["调度器"])


@router.get("/status", summary="查看调度器状态")
def status(_: dict = require("dashboard:view")):
    s = get_scheduler()
    return {"running": bool(s._thread and s._thread.is_alive()), "enabled": settings.scheduler_enabled}


@router.post("/run-once", summary="手动触发一次调度")
def run_once(_: dict = require("dashboard:view")):
    return get_scheduler().run_once()


@router.post("/start", summary="启动周期调度")
def start(interval: int | None = None, _: dict = require("agent:manage")):
    get_scheduler().start(interval)
    return {"ok": True, "running": True}


@router.post("/stop", summary="停止周期调度")
def stop(_: dict = require("agent:manage")):
    get_scheduler().stop()
    return {"ok": True, "running": False}
