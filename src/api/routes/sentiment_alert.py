"""G7 负面舆情预警接口：扫描/查看/处理预警 + 竞品拦截率。"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/sentiment", tags=["舆情预警"])


@router.post("/scan", summary="扫描品牌负面提及并触发预警")
def scan(merchant_id: int = 0, brand: str = "", _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.sentiment_alert import scan_negative_mentions

    alerts = scan_negative_mentions(merchant_id, brand=brand)
    return {"merchant_id": merchant_id, "new_alerts": len(alerts), "alerts": alerts}


@router.get("/alerts", summary="查看预警列表")
def alerts(merchant_id: int = 0, resolved: bool = False,
           _: str = require("dashboard:view")) -> List[Dict[str, Any]]:
    from ...services.sentiment_alert import get_alerts

    return get_alerts(merchant_id, resolved=resolved)


@router.post("/alerts/{alert_id}/resolve", summary="标记预警已处理")
def resolve(alert_id: int, _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.sentiment_alert import resolve_alert

    return resolve_alert(alert_id)


@router.get("/interception", summary="竞品拦截率（真实数据）")
def interception(merchant_id: int = 0, brand: str = "", competitor: str = "",
                 _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.sentiment_alert import competitor_interception

    return competitor_interception(merchant_id, brand, competitor)
