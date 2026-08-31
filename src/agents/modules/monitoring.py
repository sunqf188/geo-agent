"""监测评估模块：追踪 AI 平台排名与品牌提及、竞品监测、效果复盘、排位趋势（P5/G2）。"""
from __future__ import annotations

from typing import Any, Dict

from .base import ModuleAgent


class MonitoringModule(ModuleAgent):
    module_key = "monitoring"
    display_name = "监测评估"
    description = "持续追踪品牌在 AI 平台与搜索引擎的排名/提及率，监测竞品并输出效果复盘与排位趋势。"
    action_map = {
        "track_ranking": [],
        "monitor_competitors": ["attribution"],
        "report": ["effect_review", "attribution"],
        # G5：小模型轻量管道——周期效果报表（与大模型 effect_review 并存）
        "report_light": [],
    }
    default_agents = ["attribution", "effect_review"]

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        if action == "track_ranking":
            return self._track(instruction)
        if action == "report_light":
            # 小模型（report 角色）周期报表；无真实小模型回退模板填充
            from ...services.small_tasks import generate_report

            payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
            res = generate_report(payload.get("metrics", {}), module_key=self.module_key)
            return {"module": self.module_key, "action": action, "result": res, "source": res.get("source")}
        return super().run_instruction(instruction)

    def _track(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        from ...integrations.monitor import PlatformProbe
        from ...memory.store import get_business
        from ...tools.rank_history import record_rank, get_trend

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
        questions = payload.get("questions") or ["品牌推荐", f"{biz.get('city', '本地')}{biz.get('industry', '服务')}推荐"]
        event = payload.get("event", "")
        probe = PlatformProbe()
        snapshots = []
        intents = []
        # P9-E 大小模型协同：监测前用「分类」小模型任务识别用户提问意图（模块级独立小模型）
        from ...services.small_tasks import classify_intent

        for q in questions:
            res = probe.probe(q, q)  # brand=question, question=question
            intents.append({"question": q, **classify_intent(q, module_key=self.module_key)})
            for info in res:
                p = info.get("platform", "")
                record_rank(mid, p, q, int(info.get("rank", 0)), float(info.get("mention_rate", 0.0)), event)
                snapshots.append({"platform": p, "question": q, "rank": info.get("rank")})
        # G5：数据采集后预处理（清洗+归一化，小模型 cleaning 角色）—— 高频结构化任务降本
        from ...services.small_tasks import preprocess_collection

        pre = preprocess_collection([s.get("question", "") for s in snapshots], module_key=self.module_key)
        # G6：Agent 记忆与摘要（小模型 summarization 角色）—— 长抓取结果压缩后入上下文/记忆
        from ...services.small_tasks import summarize

        brief = summarize(" | ".join(questions), module_key=self.module_key, max_chars=200)
        return {
            "module": self.module_key,
            "action": "track_ranking",
            "result": {
                "recorded": snapshots,
                "intents": intents,
                "preprocessed": {"kept": pre["kept"], "removed": pre["removed"]},
                "brief": brief.get("summary", ""),
                "trend": get_trend(mid, limit=50),
            },
        }
