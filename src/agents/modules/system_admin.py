"""系统管理与多租户运营模块（P5/A1 模块八）：租户/计费/审计聚合视图。
直接编排 services.billing / branding / agency，不依赖外部子 Agent。"""
from __future__ import annotations

from typing import Any, Dict

from .base import ModuleAgent


class SystemAdminModule(ModuleAgent):
    module_key = "system_admin"
    display_name = "系统管理"
    description = "多租户运营：租户隔离、计费套餐、角色权限与系统审计聚合视图。"
    action_map = {
        "tenant_summary": [],
        "billing_summary": [],
        "audit_summary": [],
    }
    default_agents: list = []

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "tenant_summary") if isinstance(instruction, dict) else "tenant_summary"
        if action == "tenant_summary":
            return self._tenant()
        if action == "billing_summary":
            return self._billing()
        if action == "audit_summary":
            return self._audit()
        return super().run_instruction(instruction)

    def _tenant(self, _: Dict[str, Any] | None = None) -> Dict[str, Any]:
        from ...services import branding as branding_svc

        try:
            tenants = branding_svc.list_tenants()
        except Exception:
            tenants = []
        return {"module": self.module_key, "action": "tenant_summary", "result": {"tenants": tenants, "count": len(tenants)}}

    def _billing(self, _: Dict[str, Any] | None = None) -> Dict[str, Any]:
        from ...services import billing as billing_svc

        try:
            orders = billing_svc.list_orders()
        except Exception:
            orders = []
        return {"module": self.module_key, "action": "billing_summary", "result": {"orders": orders, "count": len(orders)}}

    def _audit(self, _: Dict[str, Any] | None = None) -> Dict[str, Any]:
        from ...core.db.engine import SessionLocal
        from ...core.db.models import AuditLog

        try:
            with SessionLocal() as s:
                rows = s.query(AuditLog).order_by(AuditLog.ts.desc()).limit(50).all()
                logs = [{"id": r.id, "action": r.action, "ts": r.ts.isoformat()} for r in rows]
        except Exception:
            logs = []
        return {"module": self.module_key, "action": "audit_summary", "result": {"logs": logs, "count": len(logs)}}
