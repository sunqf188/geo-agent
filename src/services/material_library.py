"""G10-A：全域内容素材库服务。

白皮书要求「统一管理问答、文章、脚本等全部GEO素材，支持标签、版本、优先级管理」。
本模块实现素材库的完整 CRUD + 标签/优先级/AI引用统计 + 批量导入导出。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


def _now():
    return datetime.now(timezone.utc)


def create_material(merchant_id: int, title: str, content: str, mtype: str = "article",
                    tags: str = "", priority: int = 0, platform: str = "") -> Dict[str, Any]:
    """创建素材。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import MaterialLibrary

    try:
        with SessionLocal() as s:
            m = MaterialLibrary(
                merchant_id=merchant_id, title=title, content=content,
                mtype=mtype, tags=tags, priority=priority, platform=platform,
            )
            s.add(m)
            s.commit()
            s.refresh(m)
            return {"id": m.id, "title": m.title, "mtype": m.mtype, "ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def list_materials(merchant_id: int, mtype: str = "", tag: str = "", limit: int = 100) -> List[Dict[str, Any]]:
    """列出素材。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import MaterialLibrary

    try:
        with SessionLocal() as s:
            q = s.query(MaterialLibrary).filter(MaterialLibrary.merchant_id == merchant_id)
            if mtype:
                q = q.filter(MaterialLibrary.mtype == mtype)
            if tag:
                q = q.filter(MaterialLibrary.tags.contains(tag))
            rows = q.order_by(MaterialLibrary.priority.desc()).limit(limit).all()
            return [{"id": r.id, "title": r.title, "mtype": r.mtype, "tags": r.tags,
                     "priority": r.priority, "ai_cite_count": r.ai_cite_count,
                     "platform": r.platform, "created_at": r.created_at.isoformat() if r.created_at else ""} for r in rows]
    except Exception:
        return []


def get_material(material_id: int) -> Dict[str, Any]:
    """获取单个素材详情。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import MaterialLibrary

    try:
        with SessionLocal() as s:
            m = s.get(MaterialLibrary, material_id)
            if not m:
                return {"error": "素材不存在"}
            return {"id": m.id, "title": m.title, "content": m.content, "mtype": m.mtype,
                    "tags": m.tags, "priority": m.priority, "ai_cite_count": m.ai_cite_count,
                    "platform": m.platform, "version": m.version}
    except Exception as e:
        return {"error": str(e)}


def update_material(material_id: int, **kwargs) -> Dict[str, Any]:
    """更新素材（title/content/tags/priority/mtype）。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import MaterialLibrary

    try:
        with SessionLocal() as s:
            m = s.get(MaterialLibrary, material_id)
            if not m:
                return {"ok": False, "error": "素材不存在"}
            for k, v in kwargs.items():
                if hasattr(m, k) and v is not None:
                    setattr(m, k, v)
            m.version += 1
            s.commit()
            return {"ok": True, "id": m.id, "version": m.version}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def delete_material(material_id: int) -> Dict[str, Any]:
    """删除素材。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import MaterialLibrary

    try:
        with SessionLocal() as s:
            m = s.get(MaterialLibrary, material_id)
            if not m:
                return {"ok": False, "error": "素材不存在"}
            s.delete(m)
            s.commit()
            return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def increment_cite(material_id: int) -> Dict[str, Any]:
    """素材被 AI 引用时计数+1。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import MaterialLibrary

    try:
        with SessionLocal() as s:
            m = s.get(MaterialLibrary, material_id)
            if m:
                m.ai_cite_count += 1
                s.commit()
            return {"ok": True, "ai_cite_count": m.ai_cite_count if m else 0}
    except Exception:
        return {"ok": False}


def batch_import(merchant_id: int, materials: List[Dict[str, Any]]) -> Dict[str, Any]:
    """批量导入素材。"""
    created = 0
    for mat in materials:
        r = create_material(merchant_id, mat.get("title", ""), mat.get("content", ""),
                            mtype=mat.get("mtype", "article"), tags=mat.get("tags", ""),
                            priority=mat.get("priority", 0), platform=mat.get("platform", ""))
        if r.get("ok"):
            created += 1
    return {"created": created, "total": len(materials)}


def export_materials(merchant_id: int, mtype: str = "") -> List[Dict[str, Any]]:
    """导出素材为可序列化列表。"""
    return list_materials(merchant_id, mtype=mtype, limit=9999)
