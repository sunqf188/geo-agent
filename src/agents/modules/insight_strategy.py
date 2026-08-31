"""洞察策略模块：监测 AI 平台占位、挖掘 GEO/AEO 问题词、竞品雷达、生成三维度诊断与策略。"""
from __future__ import annotations

from .base import ModuleAgent


class InsightStrategyModule(ModuleAgent):
    module_key = "insight_strategy"
    display_name = "洞察策略"
    description = "监测 AI 平台品牌占位，挖掘用户真实提问与长尾词，输出 GEO/AEO 诊断与优化策略。"
    action_map = {
        "monitor_platforms": ["geo_optimization"],
        "mine_questions": ["keyword_mining"],
        "expand_keywords": ["keyword_expansion"],
        "diagnose_gap": ["content_gap"],  # P3/B 内容缺口诊断
        "diagnose": [],  # 由 _diagnose 自定义处理（三维度诊断）
        "monitor_competitors": [],  # 由 _competitors 自定义处理（竞品雷达）
    }
    default_agents = ["keyword_mining", "geo_optimization"]

    def run_instruction(self, instruction: dict) -> dict:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        if action == "diagnose":
            return self._diagnose()
        if action == "monitor_competitors":
            return self._competitors(instruction)
        return super().run_instruction(instruction)

    def _diagnose(self) -> dict:
        from ...memory.store import get_business
        from ...tools.geo_diagnostic import diagnose_brand

        biz = get_business() or {}
        # P9-E 大小模型协同：用「分类」小模型任务识别典型用户提问意图，辅助策略定向
        from ...services.small_tasks import classify_intent

        sample_q = f"{biz.get('name', '本品牌')} 是什么"
        intent = classify_intent(sample_q, module_key=self.module_key)
        result = diagnose_brand(biz)
        result["intent"] = intent
        return {
            "module": self.module_key,
            "action": "diagnose",
            "result": result,
        }

    def _competitors(self, instruction: dict) -> dict:
        from ...integrations.monitor import CompetitorRadar
        from ...memory.store import get_business

        biz = get_business() or {}
        payload = instruction.get("payload") or {}
        competitors = payload.get("competitors") or ["竞品A", "竞品B"]
        radar = CompetitorRadar()
        return {
            "module": self.module_key,
            "action": "monitor_competitors",
            "result": radar.scan(biz.get("industry", "本地生活"), competitors),
        }
