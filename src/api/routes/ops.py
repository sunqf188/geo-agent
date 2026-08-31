"""运营数据接口（P9-D 数据可视化与运营）：看板聚合 + 报表导出。"""
from __future__ import annotations

from fastapi import APIRouter, Response, Query, Depends
from fastapi.responses import JSONResponse

from .deps import require, dashboard_scope

router = APIRouter(prefix="/api/v1/ops", tags=["运营数据"])


@router.get("/dashboard", summary="运营看板数据（漏斗/趋势/渠道/TOP内容）")
def ops_dashboard(merchant_id: int = Depends(dashboard_scope), _: str = require("dashboard:view")):
    from ...services.ops import get_ops_dashboard

    return get_ops_dashboard(merchant_id)


@router.get("/export", summary="运营指标导出（CSV/JSON）")
def ops_export(merchant_id: int = Depends(dashboard_scope), _: str = require("dashboard:view"),
               fmt: str = Query("csv")):
    from ...services.ops import export_metrics

    if fmt == "json":
        return JSONResponse({"rows": export_metrics(merchant_id, "json")})
    csv = export_metrics(merchant_id, "csv")
    return Response(
        content=csv,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=ops_metrics_{merchant_id}.csv"},
    )
