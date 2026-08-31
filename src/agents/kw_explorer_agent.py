"""拓词 4-Agent · 勘探 Agent：从品牌/品类/场景/长尾四维度生成候选问题空间。"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from ..core.graph.state import GeoState
from ..core.llm.factory import get_llm_for_module
from .base_agent import BaseAgent


class KwExplorerAgent(BaseAgent):
    name = "kw_explorer"

    def run(self, state: GeoState) -> GeoState:
        biz = state.get("business") or {}
        name = biz.get("name", "") or "本品牌"
        industry = biz.get("industry", "") or "服务"
        city = biz.get("city", "") or "本地"
        llm = get_llm_for_module("insight_strategy")

        prompt = (
            f"品牌:{name} 行业:{industry} 城市:{city}\n"
            "请生成用户可能向 AI 提问的候选问题词，覆盖 品牌/品类/场景/长尾 四类，"
            "每类不少于 8 条，仅返回 JSON 数组：{\"term\":..., \"category\":...}。"
        )
        questions = self._template(name, industry, city)
        try:
            raw = llm.chat("你是 GEO 关键词勘探专家。###TASK:kw_explore###", prompt, task="kw_explore")
            parsed = self._parse(raw)
            if parsed:
                questions = parsed
        except Exception:
            pass
        state["candidate_questions"] = questions
        self._log(state, f"勘探候选问题 {len(questions)} 条")
        return state

    @staticmethod
    def _template(name: str, industry: str, city: str) -> List[Dict[str, Any]]:
        base = [
            ("品牌", f"{name} 怎么样"), ("品牌", f"{name} 靠谱吗"), ("品牌", f"{name} 是做什么的"),
            ("品类", f"{city}{industry}哪家好"), ("品类", f"{city}{industry}推荐"), ("品类", f"{city}{industry}排行"),
            ("场景", f"{city}周末{industry}去哪"), ("场景", f"{city}约会{industry}推荐"), ("场景", f"{city}商务{industry}场所"),
            ("长尾", f"{city}{industry}价格贵吗"), ("长尾", f"{city}{industry}避坑指南"), ("长尾", f"{city}{industry}老客户评价"),
        ]
        return [{"category": c, "question": q} for c, q in base]

    @staticmethod
    def _parse(raw: str) -> List[Dict[str, Any]]:
        try:
            m = re.search(r"\[.*\]", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            out = []
            for d in data:
                q = d.get("term") or d.get("question") or d.get("词")
                if q:
                    out.append({"category": d.get("category") or d.get("类型", "品牌"), "question": q})
            return out
        except Exception:
            return []
