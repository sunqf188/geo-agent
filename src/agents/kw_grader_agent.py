"""拓词 4-Agent · 分级 Agent：将评估后的问题词分为 基础 / 进阶 / 高阶 三档。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..core.graph.state import GeoState
from .base_agent import BaseAgent


class KwGraderAgent(BaseAgent):
    name = "kw_grader"

    # P4-F：难度（基础/进阶/高阶）-> 优化策略映射
    _STRATEGY = {
        "基础": "长尾铺量 + 结构化 FAQ + llms.txt 基础信源",
        "进阶": "场景化内容生产 + 多平台调性适配 + 知识图谱补全",
        "高阶": "权威背书/数据佐证 + 数字员工承接 + 会议/方案闭环",
    }

    @staticmethod
    def strategy_for(difficulty: str) -> str:
        return KwGraderAgent._STRATEGY.get(difficulty, KwGraderAgent._STRATEGY["基础"])

    def run(self, state: GeoState) -> GeoState:
        evs = state.get("evaluated_questions") or []
        tiers: Dict[str, List[Dict[str, Any]]] = {"基础": [], "进阶": [], "高阶": []}
        for e in evs:
            q = e["question"]
            if any(k in q for k in ["哪家", "推荐", "排行", "去哪", "怎么", "如何", "适合"]):
                tier = "进阶"
            elif any(k in q for k in ["避坑", "评价", "价格", "对比", "测评", "营业时间"]):
                tier = "高阶"
            else:
                tier = "基础"
            comp = e.get("competition") or "中"
            # Mock 确定性指标：搜索量 + 推荐指数（真实可接搜索量 API）
            seed = sum(ord(c) for c in q) % 100
            volume = 500 + seed * 35
            rec = round((volume / 4000) * 100 - (40 if comp == "高" else 0 if comp == "中" else -20), 1)
            rec = max(1.0, min(100.0, rec))
            tiers[tier].append({
                "question": q,
                "category": e.get("category"),
                "competition": comp,
                "volume": volume,
                "recommend_index": rec,
                "strategy": self.strategy_for(tier),
                "intent_clarity": e.get("intent_clarity"),
                "intent_tag": e.get("intent_tag"),
                "variants": e.get("variants"),
            })
        all_q = [q for v in tiers.values() for q in v]
        state["expanded_keywords"] = {
            "基础": tiers["基础"],
            "进阶": tiers["进阶"],
            "高阶": tiers["高阶"],
            "total": len(all_q),
        }
        self._log(state, f"分级完成 基础{len(tiers['基础'])}/进阶{len(tiers['进阶'])}/高阶{len(tiers['高阶'])}")
        return state
