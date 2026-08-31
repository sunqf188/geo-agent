"""OEM 贴牌服务：代理商自定义品牌资源（logo/域名/品牌名/合同模板）。"""
from __future__ import annotations

from typing import Dict, Optional

from src.core.db.engine import SessionLocal
from src.core.db.models import Tenant


def set_branding(tenant_id: int, branding: Dict) -> Dict:
    with SessionLocal() as s:
        t = s.get(Tenant, tenant_id)
        if not t:
            raise ValueError("租户不存在")
        t.branding = branding
        s.commit()
        return t.branding


def get_branding(tenant_id: int) -> Optional[Dict]:
    with SessionLocal() as s:
        t = s.get(Tenant, tenant_id)
        return t.branding if t else None


def get_branding_by_slug(slug: str) -> Optional[Dict]:
    with SessionLocal() as s:
        t = s.query(Tenant).filter(Tenant.slug == slug).first()
        return t.branding if t else None


def ensure_tenant(name: str, slug: str, commission_rate: float = 0.3, region_city: str = "") -> int:
    with SessionLocal() as s:
        t = s.query(Tenant).filter(Tenant.slug == slug).first()
        if not t:
            t = Tenant(name=name, slug=slug, commission_rate=commission_rate, region_city=region_city)
            s.add(t)
            s.commit()
            return t.id
        return t.id


def list_tenants() -> list:
    with SessionLocal() as s:
        return [
            {"id": t.id, "name": t.name, "slug": t.slug, "commission_rate": t.commission_rate,
             "region_city": t.region_city}
            for t in s.query(Tenant).all()
        ]


# P6/N11：OEM 贴牌客服（品牌名/Logo/客服号对外展示）
DEFAULT_SUPPORT = {"brand": "维智 GEO-AEO", "support_contact": "service@weizhi.example", "logo": ""}


def set_support(tenant_id: int, support: Dict) -> Dict:
    with SessionLocal() as s:
        t = s.get(Tenant, tenant_id)
        if not t:
            raise ValueError("租户不存在")
        b = t.branding or {}
        b["support"] = support
        t.branding = b
        s.commit()
        return t.branding


def get_support(tenant_id: int | None = None) -> Dict:
    if not tenant_id:
        return dict(DEFAULT_SUPPORT)
    with SessionLocal() as s:
        t = s.get(Tenant, tenant_id)
        if not t or not t.branding:
            return dict(DEFAULT_SUPPORT)
        return dict(DEFAULT_SUPPORT, **(t.branding.get("support") or {}))
