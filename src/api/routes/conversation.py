"""会话式业务承接接口（P3-D）：用户咨询 → 智能客服应答 + 自动线索归集 + 业务资产生成。

形成「GEO 可见度 → 咨询 → 线索 → 数字员工/AI落地页/会议/方案」的闭环入口。
"""
from __future__ import annotations

import threading
from typing import Dict, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/conversation", tags=["业务承接会话"])

_SESSIONS: Dict[str, list] = {}
_LOCK = threading.Lock()
_SEQ = 0


class ChatIn(BaseModel):
    message: str
    session_id: Optional[str] = None
    merchant_id: int = 0


def _next_session() -> str:
    global _SEQ
    with _LOCK:
        _SEQ += 1
        return f"s{_SEQ}"


def _customer_reply(message: str) -> str:
    try:
        from ...agents.customer_service_agent import CustomerServiceAgent
        from ...core.graph.state import GeoState
        from ...memory.store import get_business

        state: GeoState = {
            "messages": [{"role": "user", "content": message}],
            "business": get_business() or {},
        }
        out = CustomerServiceAgent().run(state)
        leads = out.get("leads") or []
        if leads:
            return getattr(leads[-1], "answer", "") or "感谢咨询，我们会尽快与您联系。"
    except Exception:
        pass
    return "感谢您的咨询，我们已记录您的需求，专员将尽快与您联系。"


@router.post("/chat", summary="业务承接会话（咨询应答 + 线索归集 + 资产生成）")
def chat(c: ChatIn, _: str = require("dashboard:view")):
    global _SESSIONS
    sid = c.session_id or _next_session()
    with _LOCK:
        hist = _SESSIONS.setdefault(sid, [])
        hist.append({"role": "user", "content": c.message})

    reply = _customer_reply(c.message)

    from ...agents.modules.business_conversion import BusinessConversionModule

    conv = BusinessConversionModule().run_instruction({
        "action": "convert",
        "payload": {"message": c.message, "merchant_id": c.merchant_id, "source": "会话"},
    })
    res = conv.get("result", {})
    with _LOCK:
        hist.append({"role": "assistant", "content": reply})
        hist.append({"role": "system", "content": f"线索ID:{res.get('lead_id')} 意向:{res.get('intent_level')} 推荐:{res.get('recommendations')}"})
        # G3：滑窗自动摘要 —— 历史超阈值时压缩中间轮次，避免上下文无限膨胀
        if len(hist) > 20:
            from ...services.compress import compress_messages, estimate_tokens

            if estimate_tokens("\n".join(m.get("content", "") for m in hist)) > 4000:
                new_hist = compress_messages(hist, budget_tokens=4000)
                if new_hist and len(new_hist) < len(hist):
                    head = [{"role": "system", "content": "（以下为较早对话的压缩摘要）"}]
                    hist[:] = head + new_hist

    return {
        "session_id": sid,
        "reply": reply,
        "intent_level": res.get("intent_level"),
        "contact": res.get("contact"),
        "lead_id": res.get("lead_id"),
        "recommendations": res.get("recommendations"),
        "assets": res.get("assets"),
    }


@router.get("/history", summary="会话历史")
def history(session_id: str, _: str = require("dashboard:view")):
    with _LOCK:
        return {"session_id": session_id, "messages": list(_SESSIONS.get(session_id, []))}
