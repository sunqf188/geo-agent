"""对话式智能助手接口（P5/G15）：自然语言指令 -> 模块动作（Function Calling 映射）。"""
from __future__ import annotations

from fastapi import APIRouter, Body
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/chat", tags=["对话式智能助手"])


class ChatIn(BaseModel):
    text: str
    user: str = "admin"


@router.post("/command", summary="自然语言指令映射为模块动作")
def chat_command(c: ChatIn, _: str = require("dashboard:view")):
    from ...agents.customer_service_agent import resolve_command
    from ...core.dispatch import get_hub

    module, action, payload = resolve_command(c.text)
    if not module:
        return {"matched": False, "reply": "未识别指令，请参考指令目录。"}
    try:
        result = get_hub().run_module(module, {"action": action, "payload": payload})
    except Exception as e:
        result = {"error": str(e)}
    return {"matched": True, "module": module, "action": action, "result": result}


@router.get("/catalog", summary="获取指令目录（50+）")
def catalog(_: str = require("dashboard:view")):
    from ...agents.customer_service_agent import command_catalog

    return {"count": len(command_catalog()), "commands": command_catalog()}
