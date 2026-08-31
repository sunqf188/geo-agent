"""Agent 间共享状态（LangGraph StateGraph 的 schema）。

各子 Agent 统一以 GeoState 作为输入/输出，通过修改并返回该字典完成状态流转。
total=False 使字段可选，便于单 Agent 调用场景。
"""
from __future__ import annotations

from typing import Annotated, Dict, List, Optional, TypedDict


def _last_wins(existing, new):
    """通道归约：同一步内多次写入时以最新值为准（Agent 始终返回完整累加态），避免 langgraph InvalidUpdateError。"""
    return new


class BusinessProfile(TypedDict, total=False):
    name: str
    industry: str
    city: str
    geo_scope: str
    description: str
    merchant_id: int
    tenant_id: str


class Keyword(TypedDict):
    term: str
    type: str          # long_tail | question | comparison
    competition: float
    traffic: float


class ContentItem(TypedDict):
    platform: str
    title: str
    body: str


class DeliveryPlan(TypedDict):
    geo_allocation: Dict[str, float]
    time_slots: List[str]
    budget_share: Dict[str, float]
    note: str


class Lead(TypedDict):
    user_query: str
    intent: str
    high_intent: bool
    answer: str


class Report(TypedDict):
    period: str
    exposure: int
    ranking_change: str
    suggestion: str


class MediaItem(TypedDict):
    kind: str
    prompt: str
    url: str


class GeoReport(TypedDict):
    llms_txt: str
    mentions: List[Dict[str, Any]]
    site_advice: str
    geo_score: int


class AeoReport(TypedDict):
    qa_samples: int
    competitors: List[Dict[str, Any]]
    differentiation: str


class AioProfile(TypedDict):
    segments: List[str]
    private_domain_guide: str


class GeoMarketing(TypedDict):
    districts: List[str]
    audience: Dict[str, float]
    allocation: Dict[str, float]


class DistributionResult(TypedDict):
    published_to: List[str]
    blocked: List[str]
    schedule: Optional[str]


class Attribution(TypedDict):
    roi: Dict[str, float]
    budget_advice: str


class AgencyMaterial(TypedDict):
    proposal: str
    cover_letter: str
    ppt_outline: List[str]


class QualityGate(TypedDict):
    score: int
    passed: bool
    iterations: int
    suggestions: List[str]


class GeoState(TypedDict, total=False):
    task_id: Annotated[str, _last_wins]
    business: Annotated[Optional[BusinessProfile], _last_wins]
    keywords: Annotated[List[Keyword], _last_wins]
    contents: Annotated[List[ContentItem], _last_wins]
    delivery_plan: Annotated[Optional[DeliveryPlan], _last_wins]
    leads: Annotated[List[Lead], _last_wins]
    report: Annotated[Optional[Report], _last_wins]
    media: Annotated[List[MediaItem], _last_wins]
    geo_report: Annotated[Optional[GeoReport], _last_wins]
    aeo_report: Annotated[Optional[AeoReport], _last_wins]
    aio_profile: Annotated[Optional[AioProfile], _last_wins]
    geo_marketing: Annotated[Optional[GeoMarketing], _last_wins]
    distribution: Annotated[Optional[DistributionResult], _last_wins]
    attribution: Annotated[Optional[Attribution], _last_wins]
    agency_material: Annotated[Optional[AgencyMaterial], _last_wins]
    quality_gate: Annotated[Optional[QualityGate], _last_wins]
    errors: Annotated[Optional[Dict[str, str]], _last_wins]
    messages: Annotated[List[Dict[str, str]], _last_wins]
    current_agent: Annotated[str, _last_wins]
    error: str
