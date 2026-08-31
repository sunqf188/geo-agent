"""M7 商业赋能：代理商客户管理 / 案例库 / 区域保护 / 培训中心 / 招商物料 接口。"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body
from pydantic import BaseModel, Field

from ...services import agency as svc
from .deps import require

router = APIRouter(prefix="/api/v1/agency", tags=["代理商"])


class MerchantIn(BaseModel):
    tenant_id: int = Field(..., description="租户ID")
    name: str = Field(..., description="商户名称")
    industry: str = Field(..., description="所属行业")
    city: str = Field(..., description="所在城市")
    geo_scope: str = Field("", description="GEO 覆盖地域")


class CaseIn(BaseModel):
    industry: str = Field(..., description="行业")
    title: str = Field(..., description="案例标题")
    data: dict = Field({}, description="案例数据")


class CourseIn(BaseModel):
    title: str = Field(..., description="课程标题")
    ctype: str = Field("video", description="课程类型，默认 video")
    url: str = Field("", description="课程链接")
    content: str = Field("", description="课程内容")


@router.post("/merchant", summary="创建代理商商户")
def create_merchant(m: MerchantIn, _: str = require("merchant:manage")):
    return {"merchant_id": svc.create_merchant(m.tenant_id, m.name, m.industry, m.city, m.geo_scope)}


@router.get("/merchants", summary="列出代理商商户")
def merchants(tenant_id: int, _: str = require("merchant:manage")):
    return {"merchants": svc.list_merchants(tenant_id)}


@router.get("/region-check", summary="区域保护校验")
def region_check(tenant_id: int, city: str, _: dict = require("merchant:manage")):
    return {"allowed": svc.region_allowed(tenant_id, city)}


@router.post("/case", summary="新增案例")
def add_case(c: CaseIn, _: dict = require("agent:manage")):
    return {"case_id": svc.add_case(c.industry, c.title, c.data)}


@router.get("/cases", summary="列出案例")
def cases(industry: str | None = None, _: dict = require("dashboard:view")):
    return {"cases": svc.list_cases(industry)}


@router.post("/course", summary="新增培训课程")
def add_course(c: CourseIn, _: dict = require("agent:manage")):
    return {"course_id": svc.add_course(c.title, c.ctype, c.url, c.content)}


@router.get("/courses", summary="列出培训课程")
def courses(_: dict = require("dashboard:view")):
    return {"courses": svc.list_courses()}
