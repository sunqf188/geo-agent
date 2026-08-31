"""G8-F：GEO-R3 周报 + 预警 API 接口。"""
from __future__ import annotations

from fastapi import APIRouter, Body

from ...services import r3_monitor

router = APIRouter(prefix="/api/v1/r3", tags=["GEO-R3 监测"])


@router.post("/collect", summary="收集 R3 三维指标")
def collect_r3(merchant_id: int = 0, brand: str = ""):
    return r3_monitor.collect_r3_metrics(merchant_id, brand)


@router.get("/report/{merchant_id}", summary="获取 R3 周报")
def r3_report(merchant_id: int, brand: str = ""):
    return r3_monitor.generate_weekly_report(merchant_id, brand)


@router.get("/alerts/{merchant_id}", summary="获取 R3 异常预警")
def r3_alerts(merchant_id: int, brand: str = ""):
    report = r3_monitor.generate_weekly_report(merchant_id, brand)
    return {"alerts": report.get("alerts", []), "alert_count": report.get("alert_count", 0)}


@router.post("/alerts/resolve", summary="标记预警已处理")
def resolve_alert(alert_id: int = Body(..., embed=True)):
    return {"alert_id": alert_id, "resolved": True}
