"""地理位置营销模块（P7-C · 第10子 Agent · 4.5）：商圈圈选分析 + 地域投放管理。

包裹 geo_marketing_agent / geo_tool，对外暴露 analyze_district 与 plan_region_campaign 指令。
"""
from __future__ import annotations

from typing import Any, Dict

from .base import ModuleAgent


class LocationMarketingModule(ModuleAgent):
    module_key = "location_marketing"
    display_name = "地理位置营销"
    description = "基于地图的商圈圈选与人群分析，并按区域配置差异化营销内容与投放力度。"
    action_map = {
        "analyze_district": ["geo_marketing"],  # 商圈资源分配由功能 Agent 计算
        "plan_region_campaign": [],  # 由 _plan_region_campaign 自定义处理
    }
    default_agents = ["geo_marketing"]

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "analyze_district") if isinstance(instruction, dict) else "analyze_district"
        if action == "plan_region_campaign":
            return self._plan_region_campaign(instruction)
        if action == "analyze_district":
            from ...memory.store import get_business

            biz = get_business() or {}
            return {
                "module": self.module_key,
                "action": "analyze_district",
                "result": self._analyze_district(
                    biz.get("city", "本地"), biz.get("geo_scope", "")
                ),
            }
        return super().run_instruction(instruction)

    def _analyze_district(self, city: str, scope: str) -> Dict[str, Any]:
        from ...tools import geo_tool

        info = geo_tool.geo_analyze(city or "本地", scope or "")
        audience = info.get("audience", {})
        # Mock 结构化商圈分析报告（真实模式可接地图 API 人口/业态数据）
        report = {
            "city": city,
            "scope": scope,
            "business_districts": info.get("business_districts", []),
            "resident_population": int(audience.get("常驻", 0.5) * 1_000_000),
            "floating_population": int(audience.get("流动", 0.2) * 1_000_000),
            "age_distribution": {"18-25": 0.22, "26-35": 0.34, "36-45": 0.26, "46+": 0.18},
            "consumption_power": "中高" if audience.get("常驻", 0.5) > 0.4 else "中等",
            "main_business": ["餐饮", "零售", "生活服务", "教育"],
            "resource_allocation": {
                "核心商圈": round(audience.get("常驻", 0.5) * 0.6 + 0.2, 2),
                "居住区": round(audience.get("通勤", 0.3) * 0.5 + 0.15, 2),
                "通勤沿线": round(audience.get("流动", 0.2) * 0.5 + 0.1, 2),
            },
        }
        return report

    def _plan_region_campaign(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        from ...core.db.engine import SessionLocal
        from ...core.db.models import CampaignRegion
        from ...memory.store import get_business

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
        name = payload.get("name", "") or payload.get("city", "默认区域")
        with SessionLocal() as s:
            r = CampaignRegion(
                merchant_id=mid,
                name=name,
                city=payload.get("city", biz.get("city", "")),
                content_theme=payload.get("content_theme", ""),
                budget_quota=int(payload.get("budget_quota", 0)),
                platforms=payload.get("platforms", ""),
                priority=payload.get("priority", "mid"),
            )
            s.add(r)
            s.commit()
            return {
                "module": self.module_key,
                "action": "plan_region_campaign",
                "result": {"id": r.id, "name": r.name, "priority": r.priority},
            }
