"""子 Agent 5：效果复盘 Agent。

汇总全链路数据生成复盘报告与可执行的优化建议。"""
from __future__ import annotations

import json
import re

from ..core.graph.state import GeoState, Report
from ..core.llm.factory import get_llm
from ..tools.metrics_tool import get_metrics
from .base_agent import BaseAgent


class EffectReviewAgent(BaseAgent):
    name = "effect_review"

    def run(self, state: GeoState) -> GeoState:
        llm = get_llm()
        biz = state.get("business") or {}
        metrics = get_metrics(biz)
        summary = {
            "keywords": len(state.get("keywords", [])),
            "contents": len(state.get("contents", [])),
            "leads": len(state.get("leads", [])),
            "metrics": metrics,
        }
        system = (
            "你是 GEO 营销效果分析专家，擅长把分散的运营数据提炼成可执行的复盘结论。"
            "###TASK:effect_review###"
        )
        user = (
            f"商家:{biz.get('name','')}\n运营概要:{json.dumps(summary, ensure_ascii=False)}\n"
            "请返回 JSON 报告，字段: period, exposure(整数), ranking_change, suggestion。"
        )
        raw = llm.chat(system, user, task="effect_review")
        report = self._parse(raw)
        if report:
            state["report"] = report
            self._log(state, "生成营销复盘报告与优化建议")
        else:
            state["report"] = Report(
                period="近7日", exposure=metrics.get("exposure", 0),
                ranking_change="数据不足", suggestion="建议持续积累投放数据后复盘。",
            )
            self._log(state, "复盘报告解析失败，使用默认报告")
        return state

    @staticmethod
    def _parse(raw: str) -> Report | None:
        try:
            m = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return Report(**data)
        except Exception:
            return None
