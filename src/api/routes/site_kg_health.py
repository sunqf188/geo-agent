"""G10-B：知识图谱实体 CRUD API + G10-C：站点配置 + G10-F：系统健康监控。"""
from __future__ import annotations

from fastapi import APIRouter, Body, UploadFile, File
from pydantic import BaseModel, Field
from typing import Dict, List, Any

from ...services import kg_crud, site_config
from ...services.system_health import get_system_health
from .deps import require

router = APIRouter(prefix="/api/v1/kg", tags=["知识图谱CRUD"])


# ─── G10-B：实体 CRUD ──────────────────────────────────────

class EntityIn(BaseModel):
    entity: str
    etype: str = "brand"
    attributes: Dict[str, Any] = Field(default_factory=dict)


class RelationIn(BaseModel):
    subject: str
    predicate: str
    object: str


@router.get("/entities", summary="列出所有知识图谱实体")
def list_entities(merchant_id: int = 0):
    return {"entities": kg_crud.list_entities(merchant_id)}


@router.post("/entities", summary="添加实体")
def add_entity(p: EntityIn, merchant_id: int = 0):
    return kg_crud.add_entity(p.entity, p.etype, p.attributes, merchant_id)


@router.put("/entities/{entity}", summary="更新实体")
def update_entity(entity: str, etype: str = "", attributes: Dict[str, Any] = Body({})):
    return kg_crud.update_entity(entity, etype=etype or None, attributes=attributes or None)


@router.delete("/entities/{entity}", summary="删除实体")
def delete_entity(entity: str):
    return kg_crud.delete_entity(entity)


@router.get("/entities/{entity}/neighbors", summary="获取实体邻居关系")
def entity_neighbors(entity: str):
    return kg_crud.get_entity_neighbors(entity)


@router.get("/relations", summary="列出所有关系")
def list_relations():
    return {"relations": kg_crud.list_relations()}


@router.post("/relations", summary="添加关系")
def add_relation(p: RelationIn):
    return kg_crud.add_relation(p.subject, p.predicate, p.object)


@router.delete("/relations", summary="删除关系")
def delete_relation(p: RelationIn):
    return kg_crud.delete_relation(p.subject, p.predicate, p.object)


# ─── G10-C：站点配置 ──────────────────────────────────────

site_router = APIRouter(prefix="/api/v1/site", tags=["站点配置"])


@site_router.post("/robots-txt", summary="生成 robots.txt")
def robots_txt(disallow_paths: List[str] = Body([]), sitemap_url: str = Body("")):
    return {"robots_txt": site_config.generate_robots_txt(disallow_paths, sitemap_url)}


@site_router.post("/sitemap/parse", summary="解析 sitemap.xml")
async def parse_sitemap(file: UploadFile = File(...)):
    content = await file.read()
    urls = site_config.parse_sitemap(content.decode("utf-8", errors="ignore"))
    analysis = site_config.analyze_sitemap(urls)
    return {"urls": urls[:100], "analysis": analysis}


@site_router.get("/diagnostic", summary="站点诊断（llms/robots/sitemap）")
def diagnostic(domain: str):
    return site_config.site_diagnostic(domain)


# ─── G10-F：系统健康监控 ──────────────────────────────────

health_router = APIRouter(prefix="/api/v1/system", tags=["系统健康"])


@health_router.get("/health", summary="系统健康指标（CPU/内存/磁盘/DB）")
def system_health():
    return get_system_health()
