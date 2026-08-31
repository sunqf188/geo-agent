"""P9-A5：通知投递接口（短信/企业微信/站内信），经集成层适配器，缺配置自动降级。"""
from __future__ import annotations

from fastapi import APIRouter, Body
from pydantic import BaseModel

from ...services import notification as svc
from .deps import require

router = APIRouter(prefix="/api/v1/notify", tags=["通知"])


class NotifyIn(BaseModel):
    recipient: str = ""
    content: str = ""


@router.post("/sms", summary="发送短信（缺 Key 降级日志）")
def send_sms(body: NotifyIn, _: dict = require("notify:send")):
    nid = svc.send(body.recipient, body.content, channel="sms")
    return {"notification_id": nid, "channel": "sms"}


@router.post("/wecom", summary="发送企业微信（缺 Webhook 降级日志）")
def send_wecom(body: NotifyIn, _: dict = require("notify:send")):
    nid = svc.send(body.recipient, body.content, channel="wecom")
    return {"notification_id": nid, "channel": "wecom"}


@router.post("/site", summary="发送站内信")
def send_site(body: NotifyIn, _: dict = require("notify:send")):
    nid = svc.send(body.recipient, body.content, channel="site")
    return {"notification_id": nid, "channel": "site"}
