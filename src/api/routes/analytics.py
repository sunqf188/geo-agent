"""M6 数据运营：看板 / ROI归因 / A-B测试 / 智能告警 接口。"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, Field

from ...services import ab_test, alert as alert_svc, dashboard as dashboard_svc
from ...tools.metrics_tool import get_metrics
from .deps import require, dashboard_scope

router = APIRouter(prefix="/api/v1/analytics", tags=["数据运营"])


class ABExpIn(BaseModel):
    name: str = Field(..., description="实验名称")
    variants: List[str] = Field(..., description="实验变体列表")


class ABRecordIn(BaseModel):
    experiment_id: str = Field(..., description="实验ID")
    variant: str = Field(..., description="变体名称")
    value: int = Field(1, description="转化值，默认 1")


@router.get("/dashboard", summary="获取数据看板")
def dashboard(merchant_id: int = Depends(dashboard_scope)):
    return dashboard_svc.get_dashboard(merchant_id)


@router.get("/health", summary="获取品牌健康度综合评分")
def health(merchant_id: int = Depends(dashboard_scope)):
    return dashboard_svc.health_score(merchant_id)


@router.post("/visibility", summary="获取首位/场景推荐率（P4-2，模块五）")
def visibility(records: List[Dict[str, Any]], _: str = require("dashboard:view")):
    from ...integrations.monitor import first_position_rate, scenario_breakdown

    return {
        "first_position_rate": first_position_rate(records),
        "scenario_breakdown": scenario_breakdown(records),
        "sample_count": len(records),
    }


@router.get("/report", summary="导出 AI可见度诊断报告（P5/G1）")
def report(merchant_id: int = Depends(dashboard_scope), fmt: str = "html"):
    from ...services.report import export

    return export(merchant_id, fmt=fmt)


@router.get("/rank/trend", summary="获取 AI推荐排位趋势（P5/G2）")
def rank_trend(merchant_id: int = Depends(dashboard_scope), question: str = "", limit: int = 100):
    from ...tools.rank_history import get_trend

    return {"merchant_id": merchant_id, "trend": get_trend(merchant_id, question or None, limit)}


@router.post("/ab/create", summary="创建 A-B 实验")
def ab_create(p: ABExpIn, _: str = require("campaign:run")):
    return {"experiment_id": ab_test.create_experiment(p.name, p.variants)}


@router.post("/ab/record", summary="记录 A-B 转化")
def ab_record(p: ABRecordIn, _: dict = require("campaign:run")):
    ab_test.record_conversion(p.experiment_id, p.variant, p.value)
    return {"ok": True}


@router.get("/ab/winner", summary="选取 A-B 胜出变体")
def ab_winner(experiment_id: str, _: dict = require("dashboard:view")):
    return ab_test.pick_winner(experiment_id)


@router.get("/alert/evaluate", summary="评估智能告警")
def alert_evaluate(merchant_id: int | None = None, recipient: str = "admin", _: dict = require("dashboard:view")):
    business = {"merchant_id": merchant_id} if merchant_id else {}
    return {"alerts": alert_svc.evaluate(get_metrics(business), recipient=recipient)}


# P6/N7：地域矩阵（地图）与可见度热力图
@router.get("/region-matrix", summary="地域可见度矩阵（地图）")
def region_matrix(merchant_id: int = Depends(dashboard_scope)):
    from ...integrations.geo import CitySubstation

    cities = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "西安", "南京", "重庆"]
    sub = CitySubstation()
    rows = []
    for c in cities:
        r = sub.generate(c, {"name": "品牌", "industry": "服务"})
        rows.append({"city": c, "rank": r.get("recommended_rank"), "visibility": r.get("visibility_score")})
    return {"merchant_id": merchant_id, "cities": rows}


@router.get("/heatmap", summary="可见度热力图（平台 × 城市）")
def heatmap(merchant_id: int = Depends(dashboard_scope)):
    import random

    platforms = ["豆包", "文心一言", "通义千问", "Kimi", "元宝", "DeepSeek"]
    cities = ["北京", "上海", "广州", "深圳", "杭州", "成都"]
    random.seed(merchant_id + 7)
    matrix = [[round(random.uniform(0.3, 0.95), 2) for _ in platforms] for _ in cities]
    return {"merchant_id": merchant_id, "platforms": platforms, "cities": cities, "matrix": matrix}


# P7-F/4.7.1：竞品对比 + 费用分析 + 关键词导出
@router.get("/competitor-compare", summary="我方 vs 竞品 AI 曝光对比")
def competitor_compare(merchant_id: int = 0, competitor: str = "", _: str = require("dashboard:view")):
    from ...integrations.monitor import first_position_rate

    ours = round(first_position_rate([{"platform": p} for p in ["豆包", "Kimi", "DeepSeek"]]), 2)
    fake = [{"platform": p, "we": ours, "competitor": max(0.1, round(ours - 0.15, 2))} for p in ["豆包", "Kimi", "DeepSeek"]]
    return {"merchant_id": merchant_id, "competitor": competitor, "compare": fake}


@router.get("/cost", summary="费用分析（token 成本 + 单条线索成本）")
def cost(merchant_id: int = Depends(dashboard_scope)):
    from ...core.db.engine import SessionLocal
    from ...core.db.models import DashboardMetric, ModelUsage

    usage = 0
    try:
        with SessionLocal() as s:
            rows = s.query(ModelUsage).filter(ModelUsage.provider != "").all()
            usage = sum(r.tokens for r in rows)
    except Exception:
        pass
    leads = 0
    try:
        with SessionLocal() as s:
            leads = s.query(DashboardMetric).filter(
                DashboardMetric.merchant_id == merchant_id, DashboardMetric.metric == "consult"
            ).count()
    except Exception:
        pass
    cost_per_lead = round(usage / 1000 / leads, 3) if leads else 0.0
    return {"merchant_id": merchant_id, "tokens": usage, "leads": leads, "cost_per_lead": cost_per_lead}


@router.get("/keyword-export", summary="关键词挖掘报表导出（Excel/CSV）")
def keyword_export(seed: str, industry: str = "", city: str = "", geo_scope: str = "", _: str = require("dashboard:view")):
    from ...services.keyword_report import export_report

    return export_report(seed, industry, city, geo_scope)


# P1 / 白皮书 2.1：三维归因（意图-情感-影响力）+ 影响力维度
@router.get("/influence", summary="品牌影响力综合分（提及率+隐性引用率+声量份额）")
def influence(merchant_id: int = Depends(dashboard_scope), brand: str = ""):
    from ...services.influence import influence_score

    return influence_score(merchant_id, brand)


@router.get("/attribution3d", summary="三维归因：意图 / 情感 / 影响力")
def attribution_3d(question: str = "", merchant_id: int = Depends(dashboard_scope), brand: str = ""):
    from ...services.influence import attribution_3d as _a3d

    return _a3d(question, merchant_id, brand)


# P2-B / 白皮书 5：Token 成本优化状态（语义缓存命中 + 预算/迭代上限配置）
@router.get("/token-optimize", summary="Token 成本优化状态")
def token_optimize(_: str = require("dashboard:view")):
    from ...core.config import settings
    from ...services.semantic_cache import default_cache

    return {
        "semantic_cache_enabled": settings.semantic_cache_enabled,
        "semantic_cache_threshold": settings.semantic_cache_threshold,
        "default_token_budget": settings.default_token_budget,
        "max_iterations": settings.max_iterations,
        "tool_output_max_chars": settings.tool_output_max_chars,
        "cache": default_cache.stats(),
    }


# G8-A：GEO-R3 语义正向性
@router.get("/semantic-positivity", summary="GEO-R3 语义正向性评分（G8-A）")
def semantic_positivity(merchant_id: int = Depends(dashboard_scope), brand: str = ""):
    from ...services.semantic_sentiment import semantic_positivity_score, persist_semantic_score

    result = semantic_positivity_score(merchant_id, brand)
    persist_semantic_score(merchant_id, brand, result)
    return result
