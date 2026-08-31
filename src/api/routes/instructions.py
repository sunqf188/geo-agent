"""指令调度接口：提交用户指令、查询任务、按模块消费队列、查看控制台模板。"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...core.dispatch import get_hub
from .deps import require

router = APIRouter(prefix="/api/v1/instructions", tags=["指令调度"])


class InstructionIn(BaseModel):
    module: str
    action: str = ""
    payload: Dict[str, Any] = {}
    priority: int = 1  # 1=用户指令(高优)，0=自动任务(低优)


@router.post("/submit")
def submit_instruction(req: InstructionIn, user: Dict[str, Any] = require("campaign:run")):
    """提交一条用户指令（高优车道），进入对应模块队列等待执行。"""
    hub = get_hub()
    if req.module not in hub.modules:
        raise HTTPException(status_code=400, detail=f"未知模块: {req.module}")
    return hub.submit(
        module=req.module, action=req.action, payload=req.payload,
        user=user.get("username", ""), priority=req.priority,
    )


@router.get("/{task_id}")
def get_instruction(task_id: int):
    """查询指令任务状态与结果。"""
    t = get_hub().get_task(task_id)
    if not t:
        raise HTTPException(status_code=404, detail="任务不存在")
    return t


@router.post("/{task_id}/process")
def process_instruction(task_id: int, user: Dict[str, Any] = require("campaign:run")):
    """同步执行某条指令任务（演示/测试用；生产可由后台 worker 消费队列）。"""
    res = get_hub().process_task(task_id)
    if res.get("error"):
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@router.post("/module/{module}/process")
def process_module_queue(module: str, user: Dict[str, Any] = require("campaign:run")):
    """消费某模块的待执行队列（高优优先）。"""
    hub = get_hub()
    if module not in hub.modules:
        raise HTTPException(status_code=400, detail=f"未知模块: {module}")
    return hub.process_next(module=module)
