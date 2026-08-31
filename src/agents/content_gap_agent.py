"""内容缺口诊断 Agent（P3/B）：知识库 FAQ 已覆盖 vs 拓词候选问题 → 缺口清单。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..core.graph.state import GeoState
from ..core.llm.factory import get_llm_for_module
from .base_agent import BaseAgent
from ..agents.kw_explorer_agent import KwExplorerAgent
from ..agents.modules.knowledge_asset import KnowledgeAssetModule
from ..tools.content_gap import diagnose_gap


class ContentGapAgent(BaseAgent):
    name = "content_gap"

    def run(self, state: GeoState) -> GeoState:
        biz = state.get("business") or {}
        name = biz.get("name", "") or "本品牌"
        industry = biz.get("industry", "") or "服务"
        city = biz.get("city", "") or "本地"

        # 候选问题（拓词勘探模板）
        candidates = [c["question"] for c in KwExplorerAgent._template(name, industry, city)]
        # 已覆盖：知识库 FAQ 问题 + 品牌描述
        faq = KnowledgeAssetModule().run_instruction({"action": "build_knowledge_graph"})["result"].get("faq_pairs", [])
        covered = [f.get("q", "") for f in faq] + [biz.get("description", "")]
        try:
            llm = get_llm_for_module("insight_strategy")
            raw = llm.chat(
                "你是内容缺口分析师。###TASK:content_gap###",
                f"品牌:{name} 行业:{industry}\n候选问题：{candidates}\n已覆盖FAQ：{covered}\n"
                "请返回尚未覆盖的候选问题 JSON 数组字符串。",
                task="content_gap",
            )
            import json
            import re

            m = re.search(r"\[.*\]", raw, re.S)
            parsed = json.loads(m.group(0)) if m else json.loads(raw)
            if isinstance(parsed, list) and parsed:
                candidates = [str(x) for x in parsed]
        except Exception:
            pass

        gaps = diagnose_gap(candidates, covered)
        state["content_gaps"] = gaps
        self._log(state, f"内容缺口诊断：{len(gaps)} 个未覆盖问题")
        return state
