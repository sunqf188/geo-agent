"""G10 全部 6 项差距弥补测试（~25 项）。"""
from __future__ import annotations


# ─── G10-A：素材库 ────────────────────────────────────────

def test_create_material():
    from src.services.material_library import create_material
    r = create_material(0, "测试标题", "测试内容", mtype="article", tags="geo,ai", priority=1)
    assert r["ok"] is True
    assert "id" in r


def test_list_materials():
    from src.services.material_library import create_material, list_materials
    create_material(0, "列表测试", "内容", tags="test")
    result = list_materials(0)
    assert isinstance(result, list)


def test_material_batch_import():
    from src.services.material_library import batch_import
    mats = [{"title": f"批量{i}", "content": f"内容{i}", "mtype": "qa"} for i in range(3)]
    r = batch_import(0, mats)
    assert r["created"] >= 0
    assert r["total"] == 3


def test_material_api_create():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.post("/api/v1/material/", json={"title": "API测试", "content": "内容", "mtype": "article"})
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_material_api_list():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/material/?merchant_id=0")
    assert r.status_code == 200
    assert "materials" in r.json()


# ─── G10-B：知识图谱实体 CRUD ─────────────────────────────

def test_kg_add_entity():
    from src.services.kg_crud import add_entity, delete_entity
    r = add_entity("测试品牌G10", "brand", {"industry": "科技"})
    assert r["ok"] is True
    delete_entity("测试品牌G10")  # cleanup


def test_kg_list_entities():
    from src.services.kg_crud import list_entities
    result = list_entities()
    assert isinstance(result, list)


def test_kg_add_relation():
    from src.services.kg_crud import add_entity, add_relation, delete_relation, delete_entity
    add_entity("主体G10", "brand")
    add_entity("客体G10", "product")
    r = add_relation("主体G10", "提供", "客体G10")
    assert r["ok"] is True
    delete_relation("主体G10", "提供", "客体G10")
    delete_entity("主体G10")
    delete_entity("客体G10")


def test_kg_entity_neighbors():
    from src.services.kg_crud import add_entity, add_relation, get_entity_neighbors, delete_relation, delete_entity
    add_entity("节点A", "brand")
    add_entity("节点B", "product")
    add_relation("节点A", "指向", "节点B")
    r = get_entity_neighbors("节点A")
    assert r["neighbor_count"] >= 1
    delete_relation("节点A", "指向", "节点B")
    delete_entity("节点A")
    delete_entity("节点B")


def test_kg_api_entities():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/kg/entities")
    assert r.status_code == 200
    assert "entities" in r.json()


def test_kg_api_add_entity():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.post("/api/v1/kg/entities", json={"entity": "API测试实体", "etype": "brand"})
    assert r.status_code == 200
    # cleanup
    client.delete("/api/v1/kg/entities/API测试实体")


# ─── G10-C：站点配置 ─────────────────────────────────────

def test_generate_robots_txt():
    from src.services.site_config import generate_robots_txt
    r = generate_robots_txt(disallow_paths=["/admin", "/private"], sitemap_url="https://example.com/sitemap.xml")
    assert "User-agent: *" in r
    assert "Disallow: /admin" in r
    assert "Sitemap:" in r


def test_parse_sitemap_xml():
    from src.services.site_config import parse_sitemap
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://example.com/</loc><lastmod>2026-01-01</lastmod></url>
      <url><loc>https://example.com/about</loc></url>
    </urlset>"""
    urls = parse_sitemap(xml)
    assert len(urls) == 2
    assert urls[0]["loc"] == "https://example.com/"


def test_analyze_sitemap():
    from src.services.site_config import analyze_sitemap
    urls = [{"loc": "https://a.com/1", "lastmod": "2026-01-01"}, {"loc": "https://a.com/2", "lastmod": ""}]
    r = analyze_sitemap(urls)
    assert r["total"] == 2
    assert len(r["domains"]) >= 1


def test_site_config_api_robots():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.post("/api/v1/site/robots-txt", json={"disallow_paths": ["/admin"], "sitemap_url": "https://example.com/sitemap.xml"})
    assert r.status_code == 200
    assert "robots_txt" in r.json()


# ─── G10-D：KG ↔ RAG 联动 ────────────────────────────────

def test_build_context_includes_kg():
    from src.core.rag.retriever import build_context
    ctx = build_context("测试查询")
    assert isinstance(ctx, str)
    # 不管有无数据，返回值非空
    assert len(ctx) > 0


# ─── G10-E：短视频脚本模板 ───────────────────────────────

def test_video_script_template():
    from src.core.prompt_library import get_video_script_template, list_video_script_types
    types = list_video_script_types()
    assert len(types) >= 3
    t = get_video_script_template("探店")
    assert "短视频脚本" in t or "钩子" in t


def test_prompt_library_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/knowledge/prompts?industry=餐饮&platform=抖音")
    assert r.status_code == 200
    assert "template" in r.json()


# ─── G10-F：系统健康监控 ──────────────────────────────────

def test_system_health_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/system/health")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data
    assert "cpu" in data
    assert "memory" in data
    assert "database" in data
