"""套餐分级配额约束（P7-D/6.2）：试用/基础/专业/企业 对子账号数/知识库容量/平台账号数/GEO频率 的强制约束。"""
from __future__ import annotations

from typing import Any, Dict, Tuple

# 套餐分级默认上限（features 缺省时使用）
TIERS = {
    "试用版": {"subaccount": 1, "kb_mb": 50, "platform_account": 2, "geo_freq": "daily"},
    "基础版": {"subaccount": 3, "kb_mb": 100, "platform_account": 5, "geo_freq": "daily"},
    "专业版": {"subaccount": 10, "kb_mb": 500, "platform_account": 10, "geo_freq": "daily_realtime"},
    "企业版": {"subaccount": 9999, "kb_mb": 999999, "platform_account": 9999, "geo_freq": "realtime"},
}
_DEFAULT = "基础版"


def get_limits(merchant_id: int) -> Dict[str, int]:
    """取商家当前套餐上限；无订单回退基础版。"""
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import Merchant, Order, Package

        with SessionLocal() as s:
            m = s.get(Merchant, merchant_id)
            if not m:
                return dict(TIERS[_DEFAULT])
            if m.tenant_id:
                # 代理商自定义套餐价时，沿用其指导档位（演示取基础版）
                pass
            o = s.query(Order).filter(Order.merchant_id == merchant_id).order_by(Order.id.desc()).first()
            if o:
                pkg = s.get(Package, o.package_id)
                if pkg and pkg.features:
                    f = pkg.features
                    return {
                        "subaccount": f.get("subaccount", TIERS[_DEFAULT]["subaccount"]),
                        "kb_mb": f.get("kb_mb", TIERS[_DEFAULT]["kb_mb"]),
                        "platform_account": f.get("platform_account", TIERS[_DEFAULT]["platform_account"]),
                        "geo_freq": f.get("geo_freq", TIERS[_DEFAULT]["geo_freq"]),
                    }
    except Exception:
        pass
    return dict(TIERS[_DEFAULT])


def check_subaccount(merchant_id: int) -> Tuple[bool, int, int]:
    lim = get_limits(merchant_id)
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import MerchantUser

        with SessionLocal() as s:
            used = s.query(MerchantUser).filter(MerchantUser.merchant_id == merchant_id).count()
        return used < lim["subaccount"], lim["subaccount"], used
    except Exception:
        return True, lim["subaccount"], 0


def check_platform_account(merchant_id: int, platform: str) -> Tuple[bool, int, int]:
    lim = get_limits(merchant_id)
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import PublishAccount

        with SessionLocal() as s:
            used = s.query(PublishAccount).filter(
                PublishAccount.merchant_id == merchant_id,
                PublishAccount.platform == platform,
                PublishAccount.status == "bound",
            ).count()
        return used < lim["platform_account"], lim["platform_account"], used
    except Exception:
        return True, lim["platform_account"], 0


def check_kb(merchant_id: int, add_mb: float = 0.0) -> Tuple[bool, int, float]:
    """知识库容量约束（按分片估算占用 MB，Mock）。"""
    lim = get_limits(merchant_id)
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import KnowledgeChunk

        with SessionLocal() as s:
            rows = s.query(KnowledgeChunk).filter(KnowledgeChunk.merchant_id == merchant_id).all()
            used_mb = sum(max(1, len(r.text) // 1024) / 1024 for r in rows) + add_mb
        return used_mb <= lim["kb_mb"], lim["kb_mb"], round(used_mb, 2)
    except Exception:
        return True, lim["kb_mb"], 0.0
