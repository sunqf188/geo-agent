"""子 Agent（新增）：ROI 智能归因 Agent（P5/G12 深化：全漏斗 + Shapley 多触点归因）。

多渠道流量归因、计算投入产出、给出预算分配建议，并触发智能告警评估。
"""
from __future__ import annotations

from ..core.graph.state import Attribution, GeoState
from ..services import alert as alert_svc
from ..tools.metrics_tool import get_metrics
from .base_agent import BaseAgent


class AttributionAgent(BaseAgent):
    name = "attribution"

    def run(self, state: GeoState) -> GeoState:
        m = get_metrics(state.get("business"))
        channels = m.get("channel_breakdown", {})
        # 成本基准（可配置）
        cost = {"GEO": 4000, "短视频": 3500, "地图": 2500}
        convert = int(m.get("consult", 0))
        roi = {}
        for ch, share in channels.items():
            spend = cost.get(ch, 3000)
            roi[ch] = round((convert * share * 10) / spend, 2) if spend else 0.0

        # P5/G12：全漏斗 Shapley 归因（优先于简单 ROI）
        try:
            from ..services.conversion import shapley_attribution

            mid = int((state.get("business") or {}).get("merchant_id", 0) or 0)
            shapley = shapley_attribution(mid)
            best = shapley.get("best_channel", "未知渠道")
            advice = shapley.get("advice", f"建议向 ROI 最高的『{best}』倾斜预算。")
        except Exception:
            best = max(roi, key=roi.get) if roi else "未知渠道"
            advice = f"建议向 ROI 最高的『{best}』倾斜预算；对低效渠道缩减 20% 投放。"

        alerts = alert_svc.evaluate(m, recipient=(state.get("business") or {}).get("name", "admin"))
        report = Attribution(roi=roi, budget_advice=advice)
        state["attribution"] = report
        self._log(state, f"ROI/Shapley归因完成：主导渠道 {best}，触发告警 {len(alerts)} 条")
        return state
