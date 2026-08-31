"""合规风控模块（P5/A1 模块四）：广告法校验、三阶干预、行业规则、合规审计。
直接编排 services.compliance，不依赖外部子 Agent。"""
from __future__ import annotations

from typing import Any, Dict

from .base import ModuleAgent


class ComplianceModule(ModuleAgent):
    module_key = "compliance"
    display_name = "合规风控"
    description = "毫秒级合规风控：广告法校验、三阶干预、行业规则引擎与合规审计日志。"
    action_map = {
        "scan": [],
        "three_stage": [],
        "audit": [],
    }
    default_agents: list = []

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "scan") if isinstance(instruction, dict) else "scan"
        payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
        if action == "scan":
            return self._scan(payload)
        if action == "three_stage":
            return self._three_stage(payload)
        if action == "audit":
            return self._audit(payload)
        return super().run_instruction(instruction)

    def _scan(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...services.compliance import check_compliance, check_policy, industry_rules

        text = payload.get("text", "")
        industry = payload.get("industry", "")
        return {
            "module": self.module_key,
            "action": "scan",
            "result": {
                "compliance": check_compliance(text),
                "policy": check_policy(text),
                "industry_rules": industry_rules(industry),
            },
        }

    def _three_stage(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...services.compliance import three_stage_check

        text = payload.get("text", "")
        stage = payload.get("stage", "publish")
        industry = payload.get("industry", "")
        return {
            "module": self.module_key,
            "action": "three_stage",
            "result": three_stage_check(text, stage=stage, industry=industry),
        }

    def _audit(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        from ...core.db.engine import SessionLocal
        from ...core.db.models import ComplianceLog

        limit = int(payload.get("limit", 50))
        try:
            with SessionLocal() as s:
                rows = s.query(ComplianceLog).order_by(ComplianceLog.ts.desc()).limit(limit).all()
                logs = [
                    {"id": r.id, "stage": r.stage, "passed": r.passed, "hits": r.hits, "ts": r.ts.isoformat()}
                    for r in rows
                ]
        except Exception:
            logs = []
        return {"module": self.module_key, "action": "audit", "result": {"logs": logs, "count": len(logs)}}
