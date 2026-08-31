"""消息通知服务：站内信/短信/企业微信；异常自动告警推送。

P9-A5：短信(EasySMS 思路)/企业微信 经适配器投递，缺配置时降级站内信 + 日志，
保证零外部依赖可跑。
"""
from __future__ import annotations

import os
from typing import List

from src.core.db.engine import SessionLocal
from src.core.db.models import Notification


def _deliver_external(channel: str, recipient: str, content: str) -> dict:
    """外部通道适配（SMS/企微），缺 Key 降级。"""
    try:
        if channel == "sms":
            from ...integrations.notify import send_sms

            return send_sms(recipient, content)
        if channel == "wecom":
            from ...integrations.notify import send_wecom

            webhook = os.environ.get("WECOM_WEBHOOK", "")
            return send_wecom(webhook, content)
    except Exception as e:  # 适配失败不阻塞主流程
        return {"channel": channel, "delivered": False, "error": str(e)}
    return {"channel": channel, "delivered": False}


def send(recipient: str, content: str, channel: str = "site") -> int:
    with SessionLocal() as s:
        n = Notification(recipient=recipient, content=content, channel=channel)
        s.add(n)
        s.commit()
        if channel in ("sms", "wecom"):
            _deliver_external(channel, recipient, content)
        else:
            # 站内信/默认：日志提示
            print(f"[notify:{channel}->{recipient}] {content}")
        return n.id


def list_for(recipient: str) -> List[dict]:
    with SessionLocal() as s:
        return [
            {"id": n.id, "channel": n.channel, "content": n.content, "read": n.read}
            for n in s.query(Notification).filter(Notification.recipient == recipient).all()
        ]


def alert(recipient: str, message: str, channel: str = "site") -> int:
    """告警快捷入口（曝光下降/预算异常等）。"""
    return send(recipient, f"[告警] {message}", channel=channel)
