"""业务承接闭环模块（P3-D / 白皮书「业务承接闭环」）：把 GEO 流量 → 线索 → 业务资产。

当用户在高可见度下咨询并留资/表现出购买意向时，本模块：
1. 自动抽取联系方式与意向分级
2. 写入 CRM 线索（与既有线索中台打通）
3. 生成可承接的业务资产：数字员工 / AI 落地页 / 会议邀约 / 方案 PPT
从而形成「曝光 → 咨询 → 线索 → 承接」的完整闭环。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from .base import ModuleAgent
from ..digital_employee_agent import DigitalEmployeeAgent
from ..ai_site_agent import AiSiteAgent
from ..meeting_agent import MeetingAgent
from ..ppt_agent import PptAgent


_PHONE_RE = re.compile(r"(?<!\d)(1[3-9]\d{9})(?!\d)")
_WECHAT_RE = re.compile(r"(微信|vx|VX|wx)[:：]?\s*([A-Za-z0-9_-]{5,20})")


def grade_from_message(message: str) -> tuple[str, str]:
    """返回 (intent_level, contact)。无联系方式时按意图降一级。"""
    msg = message or ""
    contact = ""
    m = _PHONE_RE.search(msg)
    if m:
        contact = m.group(1)
    else:
        w = _WECHAT_RE.search(msg)
        if w:
            contact = w.group(2)
    level = "low"
    try:
        from ..core.llm.factory import get_llm
        from ..tools.intent_tool import tag_intent

        intent = tag_intent(msg).get("intent", "")
        if intent in ("purchase", "contact", "booking"):
            level = "high" if contact else "mid"
        elif intent in ("compare", "info"):
            level = "mid" if contact else "low"
        else:
            level = "mid" if contact else "low"
    except Exception:
        level = "mid" if contact else "low"
    return level, contact


class BusinessConversionModule(ModuleAgent):
    module_key = "business_conversion"
    display_name = "业务承接闭环"
    description = "把 GEO 高可见度流量承接为线索与业务资产：数字员工 / AI 落地页 / 会议 / 方案。"
    action_map = {
        "convert": [],
        "digital_employee": [],
        "ai_site": [],
        "meeting": [],
        "ppt": [],
    }
    default_agents: list = []

    def _biz(self) -> Dict[str, Any]:
        from ...memory.store import get_business

        return get_business() or {}

    def _recommend(self, intent_level: str) -> List[str]:
        if intent_level == "high":
            return ["digital_employee", "ai_site", "meeting", "ppt"]
        if intent_level == "mid":
            return ["digital_employee", "ai_site", "meeting"]
        return ["digital_employee", "ai_site"]

    def _gen_asset(self, kind: str, biz: Dict[str, Any], intent_level: str) -> Dict[str, Any]:
        if kind == "digital_employee":
            return DigitalEmployeeAgent().generate(biz, intent_level)
        if kind == "ai_site":
            return AiSiteAgent().generate(biz, intent_level)
        if kind == "meeting":
            return MeetingAgent().generate(biz, intent_level)
        if kind == "ppt":
            return PptAgent().generate(biz, intent_level)
        return {}

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "convert") if isinstance(instruction, dict) else "convert"
        payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
        biz = self._biz()
        if action == "convert":
            return self._convert(biz, payload)
        if action in ("digital_employee", "ai_site", "meeting", "ppt"):
            intent_level = payload.get("intent_level", "mid")
            return {"module": self.module_key, "action": action,
                    "result": self._gen_asset(action, biz, intent_level)}
        return super().run_instruction(instruction)

    def _convert(self, biz: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
        message = payload.get("message", "")
        mid = int(payload.get("merchant_id", biz.get("merchant_id", 0)) or 0)
        intent_level, contact = grade_from_message(message)
        lead_id = None
        if contact:
            from ...services.crm import collect_lead

            lead_id = collect_lead(mid, payload.get("source", "会话"), contact, intent_level,
                                   notes=message[:200])
        recs = self._recommend(intent_level)
        assets = {k: self._gen_asset(k, biz, intent_level) for k in recs}
        return {
            "module": self.module_key,
            "action": "convert",
            "result": {
                "intent_level": intent_level,
                "contact": contact,
                "lead_id": lead_id,
                "recommendations": recs,
                "assets": assets,
            },
        }
