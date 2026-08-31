"""G8-B：媒体资源平台集成。

白皮书要求对接商业媒体与自媒体渠道资源平台，实现媒体查询、选择、在线付费和分发。
本模块提供媒体目录、批量查询、报价估算、分发提交与状态查询。
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List


def _now() -> datetime:
    return datetime.now(timezone.utc)


# 媒体目录（演示数据，生产环境可从外部 API 加载）
_MEDIA_CATALOG: List[Dict[str, Any]] = [
    {"id": "m001", "name": "新浪科技", "category": "科技", "tier": "TOP", "price": 2000, "coverage": "全国", "platforms": ["百度", "头条"], "region": "全国"},
    {"id": "m002", "name": "36氪", "category": "科技", "tier": "TOP", "price": 3000, "coverage": "全国", "platforms": ["百度", "知乎"], "region": "全国"},
    {"id": "m003", "name": "虎嗅", "category": "科技", "tier": "TOP", "price": 2500, "coverage": "全国", "platforms": ["百度", "头条"], "region": "全国"},
    {"id": "m004", "name": "界面新闻", "category": "财经", "tier": "TOP", "price": 1800, "coverage": "全国", "platforms": ["百度", "微信"], "region": "全国"},
    {"id": "m005", "name": "澎湃新闻", "category": "综合", "tier": "TOP", "price": 2200, "coverage": "全国", "platforms": ["百度", "头条", "微信"], "region": "全国"},
    {"id": "m006", "name": "品达科技", "category": "行业", "tier": "标准", "price": 800, "coverage": "行业", "platforms": ["百度"], "region": "全国"},
    {"id": "m007", "name": "云罗资讯", "category": "行业", "tier": "标准", "price": 600, "coverage": "行业", "platforms": ["百度", "知乎"], "region": "全国"},
    {"id": "m008", "name": "旗引传媒", "category": "行业", "tier": "标准", "price": 500, "coverage": "行业", "platforms": ["头条"], "region": "全国"},
    {"id": "m009", "name": "本地生活网", "category": "本地", "tier": "经济", "price": 200, "coverage": "城市", "platforms": ["百度"], "region": "本地"},
    {"id": "m010", "name": "都市热线", "category": "本地", "tier": "经济", "price": 150, "coverage": "城市", "platforms": ["百度", "头条"], "region": "本地"},
]


def search_outlets(industry: str = "", region: str = "", budget: float = 0, tier: str = "") -> List[Dict[str, Any]]:
    """按行业/区域/预算/层级查询媒体目录。"""
    results = _MEDIA_CATALOG[:]
    if industry:
        results = [m for m in results if industry in m.get("category", "")]
    if region:
        results = [m for m in results if region in m.get("region", "") or m.get("region") == "全国"]
    if tier:
        results = [m for m in results if m.get("tier") == tier]
    if budget > 0:
        results = [m for m in results if m.get("price", 0) <= budget]
    return results


def estimate_cost(outlets: List[Dict[str, Any]], word_count: int = 1000) -> Dict[str, Any]:
    """估算批量发稿费用与预估曝光量。"""
    total_price = sum(o.get("price", 0) for o in outlets)
    # 每千字加价 10%
    word_surcharge = max(0, (word_count - 500) / 500) * 0.1 * total_price
    estimated_reach = len(outlets) * 50000  # 每家媒体预估 5 万曝光
    return {
        "outlets_count": len(outlets),
        "base_cost": total_price,
        "word_surcharge": round(word_surcharge, 2),
        "total_cost": round(total_price + word_surcharge, 2),
        "estimated_reach": estimated_reach,
        "currency": "CNY",
    }


def submit_distribution(outlets: List[Dict[str, Any]], content: Dict[str, Any],
                        schedule_at: str = "") -> Dict[str, Any]:
    """批量提交分发任务。"""
    task_id = uuid.uuid4().hex[:16]
    outlet_ids = [o.get("id", "") for o in outlets]
    # 真实模式：向付费媒体 API 批量提交
    paid_url = os.getenv("PAID_MEDIA_URL")
    if paid_url:
        try:
            import requests
            requests.post(paid_url, json={
                "task_id": task_id,
                "outlets": outlet_ids,
                "content": content,
                "schedule_at": schedule_at,
            }, timeout=15)
            return {"task_id": task_id, "status": "submitted", "outlets": outlet_ids, "mock": False}
        except Exception:
            pass
    # Mock 回退
    return {"task_id": task_id, "status": "queued", "outlets": outlet_ids, "mock": True}


def get_distribution_status(task_id: str) -> Dict[str, Any]:
    """查询分发任务状态。"""
    paid_url = os.getenv("PAID_MEDIA_URL")
    if paid_url:
        try:
            import requests
            r = requests.get(f"{paid_url}/{task_id}", timeout=10)
            if r.status_code < 400:
                return r.json()
        except Exception:
            pass
    return {"task_id": task_id, "status": "mock_queued", "mock": True}


def cancel_distribution(task_id: str) -> Dict[str, Any]:
    """取消分发任务。"""
    paid_url = os.getenv("PAID_MEDIA_URL")
    if paid_url:
        try:
            import requests
            r = requests.post(f"{paid_url}/{task_id}/cancel", timeout=10)
            if r.status_code < 400:
                return {"task_id": task_id, "cancelled": True, "mock": False}
        except Exception:
            pass
    return {"task_id": task_id, "cancelled": True, "mock": True}
