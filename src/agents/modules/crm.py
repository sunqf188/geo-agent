"""线索 CRM 模块（P6/A2 第9子 Agent · N1）：多平台线索归集、意向分级、分配跟进、私域引流。

直接编排 services.crm，不依赖外部子 Agent。
"""
from __future__ import annotations

from typing import Any, Dict

from .base import ModuleAgent


class CrmModule(ModuleAgent):
    module_key = "crm"
    display_name = "线索CRM"
    description = "全域营销线索中台：多平台线索归集、意向分级、分配跟进与私域引流。"
    action_map = {
        "collect": [],
        "assign": [],
        "follow_up": [],
        "remind": [],
    }
    default_agents: list = []

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "collect") if isinstance(instruction, dict) else "collect"
        payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
        if action == "collect":
            return self._collect(payload)
        if action == "assign":
            return self._assign(payload)
        if action == "follow_up":
            return self._follow(payload)
        if action == "remind":
            return self._remind(payload)
        return super().run_instruction(instruction)

    def _collect(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...services.crm import collect_lead
        from ...memory.store import get_business

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        src = payload.get("source", "手动")
        contact = payload.get("contact", "")
        intent = payload.get("intent_level", "mid")
        lid = collect_lead(mid, src, contact, intent)
        return {"module": self.module_key, "action": "collect", "result": {"lead_id": lid, "source": src}}

    def _assign(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...services.crm import assign_lead

        lid = int(payload.get("lead_id", 0))
        owner = payload.get("owner", "")
        ok = assign_lead(lid, owner)
        return {"module": self.module_key, "action": "assign", "result": {"ok": ok, "owner": owner}}

    def _follow(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...services.crm import follow_up

        lid = int(payload.get("lead_id", 0))
        note = payload.get("note", "")
        ok = follow_up(lid, note)
        return {"module": self.module_key, "action": "follow_up", "result": {"ok": ok}}

    def _remind(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...services.crm import due_reminders

        mid = int(payload.get("merchant_id", 0) or 0)
        return {"module": self.module_key, "action": "remind", "result": due_reminders(mid)}
