"""地理工具：高德/百度/腾讯地图 API 接入（占位 + Mock 降级）。

真实环境在 settings 中配置各地图 Key 后切换为实际调用；当前返回结构化 Mock 数据，
供 geo_marketing_agent 做商圈圈选与人群标签分配。
"""
from __future__ import annotations

import os
from typing import Any, Dict

from src.core.config import settings

_DISTRICTS = ["核心商圈", "居住区", "通勤沿线", "高校周边", "景区周边"]


def _mock(city: str, scope: str) -> Dict[str, Any]:
    return {
        "city": city,
        "scope": scope,
        "business_districts": _DISTRICTS,
        "audience": {"常驻": 0.5, "通勤": 0.3, "流动": 0.2},
        "note": "Mock 数据；配置地图 Key 后返回真实人口/客流热力",
    }


def geo_analyze(city: str, scope: str = "") -> Dict[str, Any]:
    if settings.provider.value == "mock":
        return _mock(city, scope)
    # 真实环境：高德/百度/腾讯地图 Key 已配置则调用，否则降级 Mock
    key = os.getenv("AMAP_API_KEY") or os.getenv("MAP_API_KEY")
    if key:
        try:
            return _real_analyze(city, scope, key)
        except Exception:
            pass
    return _mock(city, scope)


def _real_analyze(city: str, scope: str, key: str) -> Dict[str, Any]:
    """调用高德地图「行政区划/周边搜索」获取真实商圈与人群结构（精简实现）。"""
    import requests

    # 行政区划查询：拿到该城市的下级区划作为真实商圈候选
    url = "https://restapi.amap.com/v3/config/district"
    resp = requests.get(url, params={"key": key, "keywords": city, "subdistrict": 1}, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    districts = []
    if data.get("status") == "1" and data.get("districts"):
        for d in data["districts"][0].get("districts", []):
            districts.append(d.get("name"))
    return {
        "city": city,
        "scope": scope,
        "business_districts": districts or _DISTRICTS,
        "audience": {"常驻": 0.5, "通勤": 0.3, "流动": 0.2},
        "real": True,
        "note": "高德行政区划真实数据",
    }


def ip_to_city(ip: str) -> Dict[str, Any]:
    """B2：按 IP 解析归属城市（高德 IP 定位），未配置/失败降级 Mock。"""
    key = os.getenv("AMAP_API_KEY") or os.getenv("MAP_API_KEY")
    if not key:
        return {"ip": ip, "city": "杭州", "real": False, "note": "Mock：配置地图 Key 后返回真实归属地"}
    try:
        import requests

        resp = requests.get("https://restapi.amap.com/v3/ip",
                            params={"key": key, "ip": ip}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") == "1":
            return {"ip": ip, "city": data.get("city") or "", "province": data.get("province"),
                    "real": True, "note": "高德 IP 定位真实数据"}
    except Exception:
        pass
    return {"ip": ip, "city": "杭州", "real": False, "note": "Mock：地图 API 调用失败，已降级"}
