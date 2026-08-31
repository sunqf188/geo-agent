"""子 Agent（新增）：地理位置全域精准营销 Agent。

调用地图工具圈选商圈、分析人群，动态分配营销资源权重。
"""
from __future__ import annotations

from ..core.graph.state import GeoMarketing, GeoState
from ..tools import geo_tool
from .base_agent import BaseAgent


class GeoMarketingAgent(BaseAgent):
    name = "geo_marketing"

    def run(self, state: GeoState) -> GeoState:
        biz = state.get("business") or {}
        city = biz.get("city", "本地")
        scope = biz.get("geo_scope", "")
        info = geo_tool.geo_analyze(city, scope)

        # 依据人群结构推算资源分配（确定性策略）
        audience = info.get("audience", {})
        alloc = {
            "核心商圈": round(audience.get("常驻", 0.5) * 0.6 + 0.2, 2),
            "居住区": round(audience.get("通勤", 0.3) * 0.5 + 0.15, 2),
            "通勤沿线": round(audience.get("流动", 0.2) * 0.5 + 0.1, 2),
        }
        gm = GeoMarketing(
            districts=info.get("business_districts", []),
            audience=audience,
            allocation=alloc,
        )
        # LLM 生成投放文案提示（可选，失败静默）
        try:
            from ..core.llm.factory import get_llm

            tip = get_llm().chat(
                "你是本地生活营销专家。",
                f"针对城市「{city}」商圈资源分配，给一句投放文案方向建议。",
                task="geo_marketing",
            )
            state["geo_marketing_ai_tip"] = tip.strip()
        except Exception:
            pass
        state["geo_marketing"] = gm
        self._log(state, f"地理营销：圈选 {len(gm['districts'])} 个商圈，生成资源分配方案")
        return state
