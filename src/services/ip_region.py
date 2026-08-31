"""G9-F：IP 地域分发。

白皮书要求「IP 地域解析（GeoLite2 离线库）」实现基于用户 IP 的地域内容分发。
本模块提供 IP→地域 映射，支持 GeoLite2 离线库（优先）和 IP 段规则（fallback）。

注意：GeoLite2 数据库需要从 MaxMind 下载并放置在 data/ 目录。
如未安装 GeoLite2，自动回退到内置 IP 段规则（演示用）。
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, Optional


# 内置 IP 段规则（演示用，覆盖主要城市）
_IP_RULES = [
    {"prefix": "10.", "region": "内网", "city": ""},
    {"prefix": "192.168.", "region": "内网", "city": ""},
    {"prefix": "114.114.", "region": "江苏", "city": "南京"},
    {"prefix": "202.96.", "region": "广东", "city": "广州"},
    {"prefix": "210.21.", "region": "上海", "city": "上海"},
    {"prefix": "61.128.", "region": "重庆", "city": "重庆"},
    {"prefix": "119.29.", "region": "北京", "city": "北京"},
    {"prefix": "183.2.", "region": "浙江", "city": "杭州"},
    {"prefix": "223.5.", "region": "浙江", "city": "杭州"},
    {"prefix": "39.104.", "region": "北京", "city": "北京"},
    {"prefix": "47.100.", "region": "上海", "city": "上海"},
    {"prefix": "120.78.", "region": "广东", "city": "深圳"},
    {"prefix": "106.14.", "region": "广东", "city": "广州"},
    {"prefix": "101.132.", "region": "山东", "city": "济南"},
    {"prefix": "103.37.", "region": "湖北", "city": "武汉"},
]

_GEOLITE_DB_PATH = os.path.join("data", "GeoLite2-City.mmdb")


def _try_geolite(ip: str) -> Optional[Dict[str, str]]:
    """尝试使用 GeoLite2 数据库解析 IP。"""
    if not os.path.exists(_GEOLITE_DB_PATH):
        return None
    try:
        import maxminddb
        reader = maxminddb.Reader(_GEOLITE_DB_PATH)
        result = reader.get(ip)
        if result:
            country = result.get("country", {}).get("names", {}).get("zh-CN", "")
            city = result.get("city", {}).get("names", {}).get("zh-CN", "")
            region = result.get("subdivisions", [{}])[0].get("names", {}).get("zh-CN", "") if result.get("subdivisions") else ""
            return {"country": country, "region": region or country, "city": city}
    except Exception:
        pass
    return None


def _fallback_by_ip(ip: str) -> Dict[str, str]:
    """回退方案：根据 IP 段前缀匹配内置规则。"""
    for rule in _IP_RULES:
        if ip.startswith(rule["prefix"]):
            return {"country": "中国", "region": rule["region"], "city": rule["city"]}
    # 默认
    return {"country": "中国", "region": "未知", "city": "未知"}


def resolve_ip_region(ip: str) -> Dict[str, Any]:
    """解析 IP 地址对应的地域信息。

    Returns:
        {ip, country, region, city, source: "geolite2"/"fallback"}
    """
    if not ip or ip in ("127.0.0.1", "::1", "localhost"):
        return {"ip": ip, "country": "中国", "region": "本地", "city": "本地", "source": "loopback"}
    # 优先 GeoLite2
    geo = _try_geolite(ip)
    if geo:
        return {"ip": ip, **geo, "source": "geolite2"}
    # 回退到 IP 段规则
    return {"ip": ip, **_fallback_by_ip(ip), "source": "fallback"}


def get_content_region(ip: str, default_region: str = "") -> str:
    """根据 IP 返回内容分发的目标地域（用于地域差异化内容生成）。"""
    region_info = resolve_ip_region(ip)
    return region_info.get("city") or region_info.get("region") or default_region


def ip_region_stats(ips: list[str]) -> Dict[str, int]:
    """统计一批 IP 的地域分布。"""
    from collections import Counter
    regions = [resolve_ip_region(ip).get("region", "未知") for ip in ips]
    return dict(Counter(regions))
