"""内容排期发布接口（P7-A/4.4.2）：队列查看 + 执行发布。"""
from __future__ import annotations

from fastapi import APIRouter, Query, Depends

from .deps import require, dashboard_scope, campaign_scope

router = APIRouter(prefix="/api/v1/distribution", tags=["内容排期"])


@router.get("/queue", summary="发布队列")
def queue(merchant_id: int = Depends(dashboard_scope), status: str = ""):
    from ...services.publish_schedule import list_queue

    return {"tasks": list_queue(merchant_id, status or None)}


@router.post("/process", summary="执行到期/待发布任务")
def process(merchant_id: int = Depends(campaign_scope), user: dict = require("campaign:run")):
    from ...services.audit import record_audit
    from ...services.publish_schedule import process_queue

    res = process_queue(merchant_id)
    record_audit(user.get("tenant_id"), "publish_process",
                 f"merchant_id={merchant_id} published={res.get('published')} failed={res.get('failed')}")
    return res


@router.post("/retry/{task_id}", summary="重试失败任务")
def retry(task_id: int, _: str = require("campaign:run")):
    from ...services.publish_schedule import retry

    return {"ok": retry(task_id)}
