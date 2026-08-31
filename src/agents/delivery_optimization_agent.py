"""子 Agent 3：投放优化 Agent。

根据实时曝光/排名指标，自动生成地域、时段、预算分配方案。"""
from __future__ import annotations

import json
import re

from ..core.graph.state import DeliveryPlan, GeoState
from ..core.llm.factory import get_llm
from ..tools.metrics_tool import get_metrics
from .base_agent import BaseAgent


class DeliveryOptimizationAgent(BaseAgent):
    name = "delivery_optimization"

    def run(self, state: GeoState) -> GeoState:
        llm = get_llm()
        biz = state.get("business") or {}
        metrics = get_metrics(biz)

        system = (
            "你是一名 GEO 投放优化专家，依据数据自动制定精准营销投放策略，"
            "目标是最大化 ROI、减少预算浪费。###TASK:delivery_optimization###"
        )
        user = (
            f"商家:{biz.get('name','')} 城市:{biz.get('city','')}\n"
            f"当前指标:{json.dumps(metrics, ensure_ascii=False)}\n"
            "请产出投放方案，仅返回 JSON，字段: "
            "geo_allocation(地域->占比), time_slots(时段数组), budget_share(渠道->占比), note。"
        )
        raw = llm.chat(system, user, task="delivery_optimization")
        plan = self._parse(raw)
        if plan:
            state["delivery_plan"] = plan
            self._log(state, "生成投放优化方案（地域/时段/预算）")
        else:
            self._log(state, "投放方案解析失败，使用默认策略")
            state["delivery_plan"] = DeliveryPlan(
                geo_allocation={"核心商圈": 0.5, "居住区": 0.3, "通勤沿线": 0.2},
                time_slots=["12:00-14:00", "18:00-21:00"],
                budget_share={"GEO": 0.4, "短视频": 0.35, "地图": 0.25},
                note="默认均匀投放",
            )
        return state

    @staticmethod
    def _parse(raw: str) -> DeliveryPlan | None:
        try:
            m = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return DeliveryPlan(**data)
        except Exception:
            return None
