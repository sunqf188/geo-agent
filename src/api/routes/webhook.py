"""G7 企业 Webhook 接口：订阅/取消/查看 + 事件推送。"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/webhook", tags=["企业Webhook"])


class SubscribeIn(BaseModel):
    url: str
    events: str = "order,lead"
    secret: str = ""
    merchant_id: int = 0


@router.post("/subscribe", summary="创建 Webhook 订阅")
def subscribe(c: SubscribeIn, _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.webhook import subscribe as _sub

    return _sub(c.merchant_id, c.url, events=c.events, secret=c.secret)


@router.post("/{sub_id}/unsubscribe", summary="取消订阅")
def unsubscribe(sub_id: int, _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.webhook import unsubscribe

    return unsubscribe(sub_id)


@router.get("/subscriptions", summary="查看已订阅")
def subscriptions(merchant_id: int = 0, _: str = require("dashboard:view")) -> List[Dict[str, Any]]:
    from ...services.webhook import list_subscriptions

    return list_subscriptions(merchant_id)


@router.post("/dispatch", summary="手动触发事件推送（测试用）")
def dispatch(event_type: str = "", payload: Dict[str, Any] = Body(default={}),
             _: str = require("dashboard:view")) -> List[Dict[str, Any]]:
    from ...services.webhook import dispatch_event

    return dispatch_event(event_type, payload)
