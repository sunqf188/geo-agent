"""子 Agent（新增）：AIO 智能交互优化 Agent。

基于线索与内容构建客户画像分层，并给出私域引流策略（与智能客服 Agent 协同）。
"""
from __future__ import annotations

from ..core.graph.state import AioProfile, GeoState
from .base_agent import BaseAgent


class AioInteractionAgent(BaseAgent):
    name = "aio_interaction"

    def run(self, state: GeoState) -> GeoState:
        biz = state.get("business") or {}
        leads = state.get("leads", [])
        high = [l for l in leads if l.get("high_intent")]

        # 客户画像分层（基于地域 + 意向）
        segments = ["高意向到店客户", "潜在对比型客户", "泛兴趣流量"]
        if high:
            segments = ["高意向到店客户"] + segments[1:]

        guide = (
            f"对 {len(high)} 名高意向客户，自动推送企业微信并发送"
            f"{biz.get('city','本地')}专属权益；对潜在对比型客户持续用 AEO 问答内容培育。"
        )
        # LLM 生成私域话术（补充）
        try:
            from ..core.llm.factory import get_llm

            script = get_llm().chat(
                "你是私域运营专家。",
                f"为「{biz.get('name','本商家')}」写一句给高意向客户的私域引流话术。",
                task="aio_interaction",
            )
            guide = guide + "\n话术参考：" + script.strip()
        except Exception:
            pass
        profile = AioProfile(segments=segments, private_domain_guide=guide)
        state["aio_profile"] = profile
        self._log(state, f"AIO交互优化：划分 {len(segments)} 类客户画像，私域引流 {len(high)} 人")
        return state
