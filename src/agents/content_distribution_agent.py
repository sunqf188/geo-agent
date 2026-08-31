"""子 Agent（新增）：全渠道内容分发 Agent。

将多平台内容批量分发，含平台适配、定时排期、违规预检（通过 channel_tool）。
"""
from __future__ import annotations

from ..core.graph.state import DistributionResult, GeoState
from ..tools import channel_tool
from .base_agent import BaseAgent


class ContentDistributionAgent(BaseAgent):
    name = "content_distribution"

    def run(self, state: GeoState) -> GeoState:
        contents = state.get("contents", [])
        # 排期：取自投放方案的时段（取第一个）
        schedule = None
        plan = state.get("delivery_plan")
        if plan and plan.get("time_slots"):
            schedule = plan["time_slots"][0]

        result = channel_tool.publish(contents, schedule=schedule)
        dist = DistributionResult(
            published_to=result.get("published_to", []),
            blocked=result.get("blocked", []),
            schedule=result.get("schedule"),
        )
        # LLM 生成平台适配建议（小模型即可，降本）
        try:
            from ..core.llm.factory import get_llm

            note = get_llm().chat(
                "你是新媒体分发策略专家。",
                f"针对已发布到 {','.join(dist['published_to']) or '各'} 平台的内容，给一条提升互动的适配建议。",
                task="content_distribution",
            )
            state["distribution_ai_note"] = note.strip()
        except Exception:
            pass
        state["distribution"] = dist
        self._log(
            state,
            f"全渠道分发：发布 {len(dist['published_to'])} 平台，拦截 {len(dist['blocked'])} 条",
        )
        return state
