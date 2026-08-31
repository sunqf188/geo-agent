"""G9-B：套餐层级功能门控。

白皮书要求「试用版/基础版/专业版/企业版」不同套餐有不同的功能限制。
当前 package_limits.py 有 check 函数但大多未调用（死代码）。
本模块提供统一的层级门控检查，供所有 API 路由在执行前调用。

支持的门控维度：
  - KB 容量（知识库上传）
  - 平台账号数（OAuth 绑定）
  - GEO 监控频率
  - AI 创作篇数/日
  - 子账号数
"""
from __future__ import annotations

from typing import Any, Dict, Optional


def get_tier(merchant_id: int) -> str:
    """获取商家当前套餐层级名称。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import Merchant, Order, Package

    try:
        with SessionLocal() as s:
            o = s.query(Order).filter(Order.merchant_id == merchant_id).order_by(Order.id.desc()).first()
            if o:
                pkg = s.get(Package, o.package_id)
                if pkg and pkg.features:
                    return pkg.features.get("tier", "基础版")
    except Exception:
        pass
    return "基础版"


def gate_kb_upload(merchant_id: int, add_mb: float = 0.0) -> Dict[str, Any]:
    """检查知识库上传是否超出套餐容量。"""
    from .package_limits import check_kb

    allowed, limit, used = check_kb(merchant_id, add_mb)
    return {
        "allowed": allowed,
        "tier": get_tier(merchant_id),
        "limit_mb": limit,
        "used_mb": used,
        "reason": "" if allowed else f"知识库容量已满（{used}/{limit} MB），请升级套餐或清理知识库",
    }


def gate_platform_account(merchant_id: int, platform: str = "") -> Dict[str, Any]:
    """检查平台账号绑定是否超出套餐限制。"""
    from .package_limits import check_platform_account

    allowed, limit, used = check_platform_account(merchant_id, platform)
    return {
        "allowed": allowed,
        "tier": get_tier(merchant_id),
        "limit": limit,
        "used": used,
        "reason": "" if allowed else f"平台 {platform} 账号数已达上限（{used}/{limit}），请升级套餐",
    }


def gate_subaccount(merchant_id: int) -> Dict[str, Any]:
    """检查子账号创建是否超出套餐限制。"""
    from .package_limits import check_subaccount

    allowed, limit, used = check_subaccount(merchant_id)
    return {
        "allowed": allowed,
        "tier": get_tier(merchant_id),
        "limit": limit,
        "used": used,
        "reason": "" if allowed else f"子账号数已达上限（{used}/{limit}），请升级套餐",
    }


def gate_ai_creation(merchant_id: int) -> Dict[str, Any]:
    """检查今日 AI 创作次数是否超出套餐限制。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import DashboardMetric
    from datetime import datetime, timezone

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tier = get_tier(merchant_id)
    # 每日 AI 创作限制
    daily_limits = {"试用版": 5, "基础版": 50, "专业版": 200, "企业版": 99999}
    limit = daily_limits.get(tier, 50)
    try:
        with SessionLocal() as s:
            used = s.query(DashboardMetric).filter(
                DashboardMetric.merchant_id == merchant_id,
                DashboardMetric.metric == "ai_creation",
                DashboardMetric.day == today,
            ).count()
    except Exception:
        used = 0
    allowed = used < limit
    return {
        "allowed": allowed,
        "tier": tier,
        "limit": limit,
        "used": used,
        "reason": "" if allowed else f"今日 AI 创作次数已达上限（{used}/{limit}），请升级套餐或明日再试",
    }


def gate_geo_frequency(merchant_id: int) -> Dict[str, Any]:
    """检查 GEO 监控频率是否在套餐允许范围内。"""
    from .package_limits import get_limits

    lim = get_limits(merchant_id)
    freq = lim.get("geo_freq", "daily")
    tier = get_tier(merchant_id)
    return {
        "allowed": True,
        "tier": tier,
        "frequency": freq,
        "reason": "" if freq != "daily" else "基础版仅支持每日监控，升级专业版可开启实时监控",
    }


def gate_all(merchant_id: int) -> Dict[str, Any]:
    """综合检查所有维度的套餐门控。"""
    return {
        "kb": gate_kb_upload(merchant_id),
        "platform_account": gate_platform_account(merchant_id),
        "subaccount": gate_subaccount(merchant_id),
        "ai_creation": gate_ai_creation(merchant_id),
        "geo_frequency": gate_geo_frequency(merchant_id),
        "tier": get_tier(merchant_id),
    }
