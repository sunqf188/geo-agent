"""G9-F：IP 地域解析 API + G9-G：城市分站效果监测。"""
from __future__ import annotations

from fastapi import APIRouter, Body

from ...services import ip_region

router = APIRouter(prefix="/api/v1/ip-region", tags=["IP地域"])


@router.post("/resolve", summary="解析 IP 地域信息")
def resolve_ip(ip: str = Body(..., embed=True)):
    return ip_region.resolve_ip_region(ip)


@router.post("/stats", summary="IP 地域分布统计")
def region_stats(ips: list[str] = Body(...)):
    return {"distribution": ip_region.ip_region_stats(ips)}


@router.post("/content-region", summary="根据 IP 获取内容分发目标地域")
def content_region(ip: str = Body(...), default_region: str = Body("")):
    return {"ip": ip, "target_region": ip_region.get_content_region(ip, default_region)}


# G9-G：城市分站效果监测
@router.get("/city-metrics/{city}", summary="城市分站效果指标（排名/提及率）")
def city_metrics(city: str):
    """G9-G：查询指定城市的分站监测数据。"""
    from ...core.db.engine import SessionLocal
    from ...core.db.models import RankSnapshot, SemanticScore

    try:
        with SessionLocal() as s:
            snaps = s.query(RankSnapshot).filter(RankSnapshot.question.contains(city)).all()
            avg_mention = sum(r.mention_rate for r in snaps) / len(snaps) if snaps else 0.0
            avg_rank = sum(r.rank for r in snaps) / len(snaps) if snaps else 0.0
            platforms = list(set(r.platform for r in snaps))
            scores = s.query(SemanticScore).filter(SemanticScore.platform.contains(city)).all()
            avg_semantic = sum(sc.score for sc in scores) / len(scores) if scores else 0.5
            return {
                "city": city,
                "avg_mention_rate": round(avg_mention, 4),
                "avg_rank": round(avg_rank, 2),
                "platform_count": len(platforms),
                "platforms": platforms,
                "semantic_pos": round(avg_semantic, 4),
                "snapshot_count": len(snaps),
            }
    except Exception:
        return {"city": city, "avg_mention_rate": 0, "avg_rank": 0, "platform_count": 0, "semantic_pos": 0.5}
