"""代理商商业赋能服务：客户管理 / 区域保护 / 案例库 / 培训中心。"""
from __future__ import annotations

from typing import Dict, List

from src.core.db.engine import SessionLocal
from src.core.db.models import CaseStudy, Course, Merchant, Tenant


def create_merchant(tenant_id: int, name: str, industry: str, city: str, geo_scope: str = "") -> int:
    """代理商开通商家账号（带区域校验）。"""
    if not region_allowed(tenant_id, city):
        raise ValueError("区域保护：该城市已被其他代理商独占")
    with SessionLocal() as s:
        m = Merchant(tenant_id=tenant_id, name=name, industry=industry, city=city, geo_scope=geo_scope)
        s.add(m)
        s.commit()
        return m.id


def list_merchants(tenant_id: int) -> List[Dict]:
    with SessionLocal() as s:
        return [
            {"id": m.id, "name": m.name, "city": m.city, "industry": m.industry}
            for m in s.query(Merchant).filter(Merchant.tenant_id == tenant_id).all()
        ]


def region_allowed(tenant_id: int, city: str) -> bool:
    """区域保护：若目标城市已被其它代理商独占，则禁止当前租户进入。"""
    with SessionLocal() as s:
        conflict = (
            s.query(Tenant)
            .filter(Tenant.region_city == city, Tenant.id != tenant_id)
            .first()
        )
        return conflict is None


def add_case(industry: str, title: str, data: dict) -> int:
    with SessionLocal() as s:
        c = CaseStudy(industry=industry, title=title, data=data)
        s.add(c)
        s.commit()
        return c.id


def list_cases(industry: str | None = None) -> List[Dict]:
    with SessionLocal() as s:
        q = s.query(CaseStudy)
        if industry:
            q = q.filter(CaseStudy.industry == industry)
        return [{"id": c.id, "title": c.title, "industry": c.industry} for c in q.all()]


def add_course(title: str, ctype: str, url: str = "", content: str = "") -> int:
    with SessionLocal() as s:
        c = Course(title=title, ctype=ctype, url=url, content=content)
        s.add(c)
        s.commit()
        return c.id


def list_courses() -> List[Dict]:
    with SessionLocal() as s:
        return [{"id": c.id, "title": c.title, "type": c.ctype} for c in s.query(Course).all()]
