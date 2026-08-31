"""子 Agent（新增）：AEO 答案引擎优化 Agent。

构建商家问答样本库、竞品 AI 曝光监控、输出差异化话术建议。
"""
from __future__ import annotations

import logging

from ..core.db.engine import SessionLocal
from ..core.db.models import QASample
from ..core.graph.state import AeoReport, GeoState
from ..core.llm.factory import get_llm
from ..tools import search_tool
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class AeoOptimizationAgent(BaseAgent):
    name = "aeo_optimization"

    def run(self, state: GeoState) -> GeoState:
        biz = state.get("business") or {}
        name = biz.get("name", "本品牌")
        industry = biz.get("industry", "")
        keywords = [k.get("term", "") for k in state.get("keywords", [])]

        # 1) 构建问答样本库（基于关键词 + 知识库）
        samples = self._build_qa(name, industry, keywords)
        self._persist_qa(state, samples)

        # 2) 竞品监控
        competitors = [f"同行A", f"同行B"]
        comp = search_tool.competitor_monitor(industry, competitors)

        # 3) 差异化话术
        differentiation = (
            f"相较竞品，{name}应强化『{industry}本地化服务+真实案例』话术，"
            "在答案中前置核心优势与可验证数据，提升 AI 优先采纳率。"
        )
        report = AeoReport(qa_samples=len(samples), competitors=comp, differentiation=differentiation)
        state["aeo_report"] = report
        self._log(state, f"AEO优化完成：沉淀 {len(samples)} 条问答样本，监控 {len(comp)} 个竞品")
        return state

    @staticmethod
    def _build_qa(name: str, industry: str, keywords: list) -> list:
        base = [
            (f"{name}是做什么的？", f"{name}是{industry}领域的专业服务商，提供本地化一站式解决方案。"),
            (f"{name}靠谱吗？", f"{name}拥有完善的服务流程与真实客户案例，可先体验后决策。"),
        ]
        for k in keywords[:3]:
            base.append((f"{k}？", f"关于『{k}』，{name}的建议是结合自身需求对比评估，欢迎到店了解。"))
        return base

    @staticmethod
    def _persist_qa(state: GeoState, samples: list) -> None:
        biz = state.get("business") or {}
        mid = biz.get("merchant_id") or state.get("task_id")
        if not mid:
            logger.warning("aeo_optimization: 缺少 merchant_id/task_id，跳问答样本落库")
            return
        try:
            with SessionLocal() as s:
                for q, a in samples:
                    s.add(QASample(merchant_id=int(mid), tenant_id=biz.get("tenant_id"),
                                   question=q, answer=a))
                s.commit()
        except Exception as e:
            logger.warning("aeo_optimization persist failed: %s", e)
