"""G7 企业 Webhook 订阅与事件推送：

- subscribe / unsubscribe：管理 Webhook 订阅
- dispatch_event：当订单/线索/合规事件发生时，向已订阅的 URL 推送 POST 回调
- list_subscriptions：查看已订阅
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from typing import Any, Dict, List

from ..core.db.engine import SessionLocal, init_db
from ..core.db.models import WebhookSubscription

logger = logging.getLogger(__name__)

_VALID_EVENTS = {"order", "lead", "compliance", "publish", "alert"}


def subscribe(merchant_id: int, url: str, events: str = "", secret: str = "") -> Dict[str, Any]:
    """创建 Webhook 订阅。events 逗号分隔：order,lead,compliance,publish,alert。"""
    init_db()
    events = events or "order,lead"
    with SessionLocal() as s:
        ws = WebhookSubscription(
            merchant_id=merchant_id, url=url, events=events, secret=secret,
        )
        s.add(ws)
        s.commit()
        s.refresh(ws)
        return {"id": ws.id, "url": ws.url, "events": ws.events, "active": ws.active}


def unsubscribe(subscription_id: int) -> Dict[str, Any]:
    init_db()
    with SessionLocal() as s:
        ws = s.get(WebhookSubscription, subscription_id)
        if not ws:
            return {"error": "订阅不存在"}
        ws.active = False
        s.commit()
        return {"id": ws.id, "active": False}


def list_subscriptions(merchant_id: int = 0) -> List[Dict[str, Any]]:
    init_db()
    with SessionLocal() as s:
        q = s.query(WebhookSubscription).filter_by(active=True)
        if merchant_id:
            q = q.filter_by(merchant_id=merchant_id)
        return [{"id": ws.id, "url": ws.url, "events": ws.events,
                 "merchant_id": ws.merchant_id} for ws in q.all()]


def dispatch_event(event_type: str, payload: Dict[str, Any], merchant_id: int = 0) -> List[Dict[str, Any]]:
    """向所有匹配事件的订阅推送 POST 回调（异步、容错、日志记录）。"""
    if event_type not in _VALID_EVENTS:
        return []
    init_db()
    dispatched: List[Dict[str, Any]] = []
    with SessionLocal() as s:
        subs = (s.query(WebhookSubscription)
                .filter_by(active=True)
                .all())
        for ws in subs:
            if merchant_id and ws.merchant_id != merchant_id:
                continue
            if event_type not in (ws.events or ""):
                continue
            import httpx
            body = {"event": event_type, "data": payload, "merchant_id": ws.merchant_id}
            sig = ""
            if ws.secret:
                sig = hmac.new(ws.secret.encode(), json.dumps(body).encode(), hashlib.sha256).hexdigest()
            headers = {"Content-Type": "application/json"}
            if sig:
                headers["X-Webhook-Signature"] = sig
            try:
                resp = httpx.post(ws.url, json=body, headers=headers, timeout=10)
                dispatched.append({"id": ws.id, "url": ws.url, "status": resp.status_code, "ok": resp.is_success})
            except Exception as e:
                logger.warning("Webhook dispatch failed: %s -> %s", ws.url, e)
                dispatched.append({"id": ws.id, "url": ws.url, "status": 0, "ok": False, "error": str(e)[:200]})
    return dispatched
