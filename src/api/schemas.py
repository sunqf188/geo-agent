"""API 数据模型 (Pydantic)。"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class BusinessProfileIn(BaseModel):
    name: str = Field(..., description="商家名称")
    industry: str = Field("", description="所属行业")
    city: str = Field("", description="所在城市")
    geo_scope: str = Field("", description="GEO 覆盖地域")
    description: str = Field("", description="业务描述")


class RunRequest(BaseModel):
    mode: Literal["pipeline", "single", "full_loop"] = Field(
        "pipeline", description="pipeline=核心5Agent闭环 | single=指定Agent | full_loop=11步全业务闭环"
    )
    agent: Optional[str] = Field(None, description="single 模式下的 Agent 名")
    user_query: Optional[str] = Field(None, description="注入一条模拟用户咨询")


class RunResponse(BaseModel):
    task_id: str = Field(..., description="任务编号")
    current_agent: str = Field(..., description="当前执行到的智能体")
    keywords: List[Dict[str, Any]] = Field([], description="挖掘出的关键词列表")
    contents: List[Dict[str, Any]] = Field([], description="生成的内容列表")
    media: List[Dict[str, Any]] = Field([], description="多模态素材列表")
    delivery_plan: Optional[Dict[str, Any]] = Field(None, description="投递优化方案（时段/渠道）")
    leads: List[Dict[str, Any]] = Field([], description="获取的潜在客户线索")
    report: Optional[Dict[str, Any]] = Field(None, description="效果复盘报告")
    geo_report: Optional[Dict[str, Any]] = Field(None, description="GEO 优化诊断报告")
    aeo_report: Optional[Dict[str, Any]] = Field(None, description="AEO 答案引擎优化报告")
    aio_profile: Optional[Dict[str, Any]] = Field(None, description="AIO 智能交互画像")
    geo_marketing: Optional[Dict[str, Any]] = Field(None, description="GEO 营销策略建议")
    distribution: Optional[Dict[str, Any]] = Field(None, description="内容分发结果")
    attribution: Optional[Dict[str, Any]] = Field(None, description="ROI 归因结果")
    agency_material: Optional[Dict[str, Any]] = Field(None, description="代理商招商物料")
    quality_gate: Optional[Dict[str, Any]] = Field(None, description="质量门（GEO 友好度评分）")
    errors: Optional[Dict[str, str]] = Field(None, description="节点级故障记录")
    error: Optional[str] = Field(None, description="整体运行错误信息")
    messages: List[Dict[str, str]] = Field([], description="对话/运行消息")


class KnowledgeUploadResponse(BaseModel):
    chunks: int = Field(..., description="本次切分的文本块数")
    total: int = Field(..., description="知识库当前总文本块数")


class ModelInfo(BaseModel):
    current: str = Field(..., description="当前模型供应商")
    available: List[str] = Field(..., description="可用模型供应商列表")
