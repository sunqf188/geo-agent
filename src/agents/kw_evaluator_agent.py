"""拓词 4-Agent · 评估 Agent：计算每个问题词的竞争密度与意图明确度（0-100）。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..core.graph.state import GeoState
from .base_agent import BaseAgent
from ..tools.intent_tool import tag_intent


class KwEvaluatorAgent(BaseAgent):
    name = "kw_evaluator"

    def run(self, state: GeoState) -> GeoState:
        sims = state.get("simulated_questions") or []
        out: List[Dict[str, Any]] = []
        for s in sims:
            q = s["question"]
            out.append({
                **s,
                "competition": self._competition(q),
                "intent_clarity": self._intent(q),
                "intent_tag": tag_intent(q),
            })
        state["evaluated_questions"] = out
        self._log(state, f"评估 {len(out)} 词竞争度/意图")
        return state

    @staticmethod
    def _competition(q: str) -> int:
        # 越高代表竞争越激烈（品牌词/长尾细节 => 竞争更低）
        if any(k in q for k in ["怎么样", "靠谱", "是做什么"]):
            return 70
        if any(k in q for k in ["避坑", "评价", "价格"]):
            return 55
        return 45

    @staticmethod
    def _intent(q: str) -> int:
        # 越高代表用户意图越明确
        if "?" in q or "？" in q:
            return 90
        if any(k in q for k in ["哪家", "推荐", "排行", "去哪", "怎么", "如何", "适合", "对比"]):
            return 85
        return 70
