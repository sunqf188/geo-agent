"""编排中枢（Supervisor）：封装多种运行模式。

模式：
- run_pipeline   —— 核心 5 Agent 闭环（关键词→内容→投放→客服→复盘）
- run_full_loop  —— 文档 11 步全业务闭环（含多模态/GEO/AEO/地理/分发/数据/招商）
- run_single     —— 动态调度单个子 Agent（按需/交互式）
"""
from __future__ import annotations

from .builder import build_full_loop_graph, build_pipeline_graph
from .state import GeoState
from ..config import settings
from ...agents.aio_interaction_agent import AioInteractionAgent
from ...agents.aeo_optimization_agent import AeoOptimizationAgent
from ...agents.agency_material_agent import AgencyMaterialAgent
from ...agents.attribution_agent import AttributionAgent
from ...agents.base_agent import BaseAgent
from ...agents.content_distribution_agent import ContentDistributionAgent
from ...agents.content_generation_agent import ContentGenerationAgent
from ...agents.customer_service_agent import CustomerServiceAgent
from ...agents.delivery_optimization_agent import DeliveryOptimizationAgent
from ...agents.effect_review_agent import EffectReviewAgent
from ...agents.geo_marketing_agent import GeoMarketingAgent
from ...agents.geo_optimization_agent import GeoOptimizationAgent
from ...agents.hot_rewrite_agent import HotRewriteAgent
from ...agents.keyword_expansion_agent import KeywordExpansionAgent
from ...agents.keyword_mining_agent import KeywordMiningAgent
from ...agents.content_gap_agent import ContentGapAgent
from ...agents.kw_evaluator_agent import KwEvaluatorAgent
from ...agents.kw_explorer_agent import KwExplorerAgent
from ...agents.kw_grader_agent import KwGraderAgent
from ...agents.kw_simulator_agent import KwSimulatorAgent
from ...agents.multimodal_generation_agent import MultimodalGenerationAgent

_AGENT_REGISTRY: dict[str, BaseAgent] = {}


def _registry() -> dict[str, BaseAgent]:
    if not _AGENT_REGISTRY:
        for a in (
            KeywordMiningAgent(),
            ContentGenerationAgent(),
            MultimodalGenerationAgent(),
            HotRewriteAgent(),
            KeywordExpansionAgent(),
            KwExplorerAgent(),
            KwSimulatorAgent(),
            KwEvaluatorAgent(),
            KwGraderAgent(),
            ContentGapAgent(),
            GeoOptimizationAgent(),
            AeoOptimizationAgent(),
            GeoMarketingAgent(),
            ContentDistributionAgent(),
            CustomerServiceAgent(),
            AioInteractionAgent(),
            AttributionAgent(),
            DeliveryOptimizationAgent(),
            EffectReviewAgent(),
            AgencyMaterialAgent(),
        ):
            _AGENT_REGISTRY[a.name] = a
    return _AGENT_REGISTRY


class Orchestrator:
    def __init__(self):
        from ...tools.registry import register_builtin_tools

        register_builtin_tools()
        self.agents = _registry()
        self.pipeline = build_pipeline_graph()
        self.full_loop = build_full_loop_graph()

    def run_pipeline(self, state: GeoState) -> GeoState:
        # G2：递归上限护栏（避免病态循环）；下限 50 保证线性全链路不被截断
        return self.pipeline.invoke(state, {"recursion_limit": max(settings.max_iterations, 50)})

    def run_full_loop(self, state: GeoState) -> GeoState:
        return self.full_loop.invoke(state, {"recursion_limit": max(settings.max_iterations, 50)})

    def run_module(self, name: str, instruction: dict) -> dict:
        """运行某个模块子 Agent（用户指令入口）；name 为模块 key。"""
        from ..dispatch import get_hub

        return get_hub().run_module(name, instruction)

    def run_single(self, agent_name: str, state: GeoState, module_key: str | None = None) -> GeoState:
        if agent_name not in self.agents:
            raise KeyError(f"未知 Agent: {agent_name}，可选: {list(self.agents)}")
        # P8-A：设置模块级模型上下文，使该 Agent 内 get_llm() 取对应模块画像（大/小模型 + API/MCP）
        from ..llm.factory import _current_module

        token = _current_module.set(module_key) if module_key else None
        try:
            return self.agents[agent_name].run(state)
        finally:
            if token is not None:
                _current_module.reset(token)

    def list_agents(self) -> list[str]:
        return list(self.agents.keys())
