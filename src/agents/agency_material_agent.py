"""子 Agent（新增）：AI 招商物料 Agent。

为代理商生成招商方案、合作建议书、案例 PPT 大纲，降低拓客物料制作成本。
"""
from __future__ import annotations

import json

from ..core.graph.state import AgencyMaterial, GeoState
from ..core.llm.factory import get_llm
from .base_agent import BaseAgent


class AgencyMaterialAgent(BaseAgent):
    name = "agency_material"

    def run(self, state: GeoState) -> GeoState:
        llm = get_llm()
        biz = state.get("business") or {}
        city = biz.get("city", "本地")
        system = (
            "你是城市代理招商专家，请基于给定城市与行业输出可直接使用的招商物料。"
            "###TASK:agency_material###"
        )
        user = (
            f"目标城市:{city} 行业:{biz.get('industry','')}\n"
            "请返回 JSON：proposal(招商方案一段), cover_letter(合作建议书一段), "
            "ppt_outline(字符串数组, 5个章节标题)。"
        )
        raw = llm.chat(system, user, task="agency_material")
        mat = self._parse(raw, city)
        state["agency_material"] = mat
        self._log(state, "生成招商方案/建议书/PPT大纲")
        return state

    @staticmethod
    def _parse(raw: str, city: str) -> AgencyMaterial:
        try:
            import re
            m = re.search(r"\{.*\}", raw, re.S)
            d = json.loads(m.group(0)) if m else json.loads(raw)
            return AgencyMaterial(
                proposal=d.get("proposal", f"{city}招商方案"),
                cover_letter=d.get("cover_letter", f"{city}合作建议书"),
                ppt_outline=d.get("ppt_outline", ["市场机会", "平台优势", "盈利模型", "案例", "合作流程"]),
            )
        except Exception:
            return AgencyMaterial(
                proposal=f"{city}招商方案（默认）",
                cover_letter=f"{city}合作建议书（默认）",
                ppt_outline=["市场机会", "平台优势", "盈利模型", "案例", "合作流程"],
            )
