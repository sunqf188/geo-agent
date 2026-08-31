"""子 Agent 1：关键词挖掘 Agent（G8-G：统一入口）。

自动挖掘地域长尾词/疑问词/对比词，过滤低质词，输出适配 GEO 收录的关键词库。
G8-G：当有种子关键词时，委托 KeywordExpansionAgent 进行 4-Agent 管线扩展。
"""
from __future__ import annotations

import json
import re

from ..core.graph.state import GeoState, Keyword
from ..core.llm.factory import get_llm
from .base_agent import BaseAgent


class KeywordMiningAgent(BaseAgent):
    name = "keyword_mining"

    def run(self, state: GeoState) -> GeoState:
        # G8-G：如果有种子关键词，委托 4-Agent 管线（勘探→模拟→评估→分级）
        seed = state.get("seed_keywords") or []
        if seed:
            try:
                from .keyword_expansion_agent import KeywordExpansionAgent
                expander = KeywordExpansionAgent()
                state = expander.run(state)
                self._log(state, f"G8-G：委托 4-Agent 管线扩展 {len(seed)} 个种子关键词")
                return state
            except Exception:
                pass  # 回退到单 Agent 模式

        llm = get_llm()
        biz = state.get("business") or {}
        system = (
            "你是一名资深的 GEO（生成式引擎优化）关键词挖掘专家，"
            "擅长结合地理位置与行业特征产出可被执行引擎优先收录的关键词。"
            "###TASK:keyword_mining###"
        )
        user = (
            f"商家名称:{biz.get('name','')} 行业:{biz.get('industry','')} "
            f"城市:{biz.get('city','')} 地域范围:{biz.get('geo_scope','')}。\n"
            "请产出 10 个优质关键词（含地域长尾词、疑问词、对比词），"
            "仅返回 JSON 数组，字段: term, type(long_tail|question|comparison), competition(0-1), traffic(0-1)。"
        )
        raw = llm.chat(system, user, task="keyword_mining")
        kws = self._parse(raw)
        state["keywords"] = kws
        self._log(state, f"挖掘并产出 {len(kws)} 个关键词")
        return state

    @staticmethod
    def _parse(raw: str) -> list[Keyword]:
        try:
            m = re.search(r"\[.*\]", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return [Keyword(**d) for d in data]
        except Exception:
            return []
