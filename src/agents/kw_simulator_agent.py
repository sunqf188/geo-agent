"""拓词 4-Agent · 模拟 Agent：将候选问题改写为真实用户口语化提问变体。"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from ..core.graph.state import GeoState
from ..core.llm.factory import get_llm_for_module
from .base_agent import BaseAgent


class KwSimulatorAgent(BaseAgent):
    name = "kw_simulator"

    def run(self, state: GeoState) -> GeoState:
        cands = state.get("candidate_questions") or []
        llm = get_llm_for_module("insight_strategy")
        out: List[Dict[str, Any]] = []
        for c in cands:
            q = c["question"]
            variants = [q]
            try:
                raw = llm.chat(
                    "你是用户提问模拟器，负责把书面问题改写为真实口语提问。###TASK:kw_simulate###",
                    f"把问题「{q}」改写为 2 种更口语化的真实用户提问，仅返回 JSON 字符串数组。",
                    task="kw_simulate",
                )
                vs = self._parse(raw)
                if vs:
                    variants = [q] + vs
            except Exception:
                pass
            out.append({"question": q, "category": c.get("category"), "variants": variants[:3]})
        state["simulated_questions"] = out
        self._log(state, f"模拟真实提问 {len(out)} 组")
        return state

    @staticmethod
    def _parse(raw: str) -> List[str]:
        try:
            m = re.search(r"\[.*\]", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return [str(x) for x in data if isinstance(x, str)][:2]
        except Exception:
            return []

    # P4-F：平台引用结构模拟 —— 预测各 AI 平台在回答该问题时「如何引用品牌」
    _PLATFORM_CITATION_STYLE = {
        "豆包": "直接给出品牌名 + 一句话定位",
        "文心一言": "列点式推荐，品牌置于推荐首位",
        "通义千问": "以「据XX」引用品牌官网/知识库",
        "Kimi": "长文综述中嵌入品牌段落并附来源",
        "元宝": "对话式自然提及，附可信度标注",
        "DeepSeek": "推理链中明确引用品牌论据",
    }

    def simulate_citation_structure(self, brand: str, question: str, platforms: list | None = None) -> dict:
        plats = platforms or list(self._PLATFORM_CITATION_STYLE.keys())
        out = {}
        for p in plats:
            style = self._PLATFORM_CITATION_STYLE.get(p, "概括为要点并提及品牌")
            out[p] = {
                "style": style,
                "example_citation": f"（{p} 示例）{brand}：{style}。",
                "likely_rank": 1 if "首位" in style or "推荐首位" in style else 2,
            }
        return {"brand": brand, "question": question, "platforms": out}
