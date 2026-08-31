"""G10-A：全域内容素材库 API + G10-B：知识图谱实体 CRUD + G10-C：站点配置 + G10-F：系统健康。"""
from __future__ import annotations

from fastapi import APIRouter, Body, UploadFile, File
from pydantic import BaseModel, Field
from typing import List

from ...services import material_library as ml_svc
from ...services import kg_crud as kg_svc
from ...services import site_config
from ...services.system_health import get_system_health
from .deps import require

router = APIRouter(prefix="/api/v1/material", tags=["全域素材库"])


# ─── G10-A：素材库 CRUD ────────────────────────────────────

class MaterialIn(BaseModel):
    title: str = ""
    content: str = ""
    mtype: str = "article"
    tags: str = ""
    priority: int = 0
    platform: str = ""


class MaterialBatchIn(BaseModel):
    materials: List[MaterialIn] = Field(default_factory=list)


@router.post("/", summary="创建素材")
def create(p: MaterialIn, merchant_id: int = 0):
    return ml_svc.create_material(merchant_id, p.title, p.content, p.mtype, p.tags, p.priority, p.platform)


@router.get("/", summary="列出素材")
def list_all(merchant_id: int = 0, mtype: str = "", tag: str = ""):
    return {"materials": ml_svc.list_materials(merchant_id, mtype, tag)}


@router.get("/{material_id}", summary="获取素材详情")
def get_one(material_id: int):
    return ml_svc.get_material(material_id)


@router.put("/{material_id}", summary="更新素材")
def update(material_id: int, p: MaterialIn):
    return ml_svc.update_material(material_id, title=p.title, content=p.content,
                                  mtype=p.mtype, tags=p.tags, priority=p.priority, platform=p.platform)


@router.delete("/{material_id}", summary="删除素材")
def delete(material_id: int):
    return ml_svc.delete_material(material_id)


@router.post("/import", summary="批量导入素材")
def batch_import(p: MaterialBatchIn, merchant_id: int = 0):
    mats = [{"title": m.title, "content": m.content, "mtype": m.mtype,
             "tags": m.tags, "priority": m.priority, "platform": m.platform} for m in p.materials]
    return ml_svc.batch_import(merchant_id, mats)


@router.get("/export/all", summary="导出全部素材")
def export_all(merchant_id: int = 0, mtype: str = ""):
    return {"materials": ml_svc.export_materials(merchant_id, mtype)}


@router.post("/{material_id}/cite", summary="AI 引用计数+1")
def cite(material_id: int):
    return ml_svc.increment_cite(material_id)
