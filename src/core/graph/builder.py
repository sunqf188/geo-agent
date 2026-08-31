"""LangGraph 流水线图：关键词挖掘→内容生成→投放优化→智能客服→效果复盘。"""
from __future__ import annotations

import logging

from langgraph.graph import END, StateGraph

from ...agents.content_generation_agent import ContentGenerationAgent
from ...agents.customer_service_agent import CustomerServiceAgent
from ...agents.delivery_optimization_agent import DeliveryOptimizationAgent
from ...agents.effect_review_agent import EffectReviewAgent
from ...agents.keyword_mining_agent import KeywordMiningAgent
from ...agents.multimodal_generation_agent import MultimodalGenerationAgent
from ...agents.geo_optimization_agent import GeoOptimizationAgent
from ...agents.aeo_optimization_agent import AeoOptimizationAgent
from ...agents.geo_marketing_agent import GeoMarketingAgent
from ...agents.content_distribution_agent import ContentDistributionAgent
from ...agents.aio_interaction_agent import AioInteractionAgent
from ...agents.attribution_agent import AttributionAgent
from ...agents.agency_material_agent import AgencyMaterialAgent
from .state import GeoState

logger = logging.getLogger(__name__)


def _safe_node(name: str, fn):
    """节点级故障隔离：单 Agent 异常不影响整图，错误写入 state.errors。"""

    def _w(state: GeoState) -> GeoState:
        try:
            return fn(state)
        except Exception as e:  # noqa: BLE001
            logger.warning("agent %s failed: %s", name, e)
            new_state = dict(state)
            errs = dict(new_state.get("errors") or {})
            errs[name] = str(e)
            new_state["errors"] = errs
            return new_state

    return _w


def build_pipeline_graph():
    graph = StateGraph(GeoState)
    graph.add_node("keyword_mining", _safe_node("keyword_mining", KeywordMiningAgent().run))
    graph.add_node("content_generation", _safe_node("content_generation", ContentGenerationAgent().run))
    graph.add_node("delivery_optimization", _safe_node("delivery_optimization", DeliveryOptimizationAgent().run))
    graph.add_node("customer_service", _safe_node("customer_service", CustomerServiceAgent().run))
    graph.add_node("effect_review", _safe_node("effect_review", EffectReviewAgent().run))

    graph.set_entry_point("keyword_mining")
    graph.add_edge("keyword_mining", "content_generation")
    graph.add_edge("content_generation", "delivery_optimization")
    graph.add_edge("delivery_optimization", "customer_service")
    graph.add_edge("customer_service", "effect_review")
    graph.add_edge("effect_review", END)
    return graph.compile()


def build_full_loop_graph():
    """文档 11 步业务闭环：资料(RAG) → 关键词 → 内容 → 多模态 → GEO → AEO →
    地理 → 分发 → 客服 → AIO → ROI归因/告警 → 复盘 → 招商物料。"""
    graph = StateGraph(GeoState)
    nodes = {
        "keyword_mining": KeywordMiningAgent(),
        "content_generation": ContentGenerationAgent(),
        "multimodal_generation": MultimodalGenerationAgent(),
        "geo_optimization": GeoOptimizationAgent(),
        "aeo_optimization": AeoOptimizationAgent(),
        "geo_marketing": GeoMarketingAgent(),
        "content_distribution": ContentDistributionAgent(),
        "customer_service": CustomerServiceAgent(),
        "aio_interaction": AioInteractionAgent(),
        "attribution": AttributionAgent(),
        "delivery_optimization": DeliveryOptimizationAgent(),
        "effect_review": EffectReviewAgent(),
        "agency_material": AgencyMaterialAgent(),
    }
    for name, agent in nodes.items():
        graph.add_node(name, _safe_node(name, agent.run))

    graph.set_entry_point("keyword_mining")
    graph.add_edge("keyword_mining", "content_generation")
    graph.add_edge("content_generation", "multimodal_generation")
    graph.add_edge("multimodal_generation", "geo_optimization")
    graph.add_edge("geo_optimization", "aeo_optimization")
    graph.add_edge("aeo_optimization", "geo_marketing")
    graph.add_edge("geo_marketing", "customer_service")
    graph.add_edge("customer_service", "aio_interaction")
    graph.add_edge("aio_interaction", "attribution")
    graph.add_edge("attribution", "delivery_optimization")
    graph.add_edge("delivery_optimization", "content_distribution")
    graph.add_edge("content_distribution", "effect_review")
    graph.add_edge("effect_review", "agency_material")
    graph.add_edge("agency_material", END)
    return graph.compile()
