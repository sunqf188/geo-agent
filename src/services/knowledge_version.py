"""知识版本管理服务（P5/G4）：知识库快照、回滚与版本列表。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def snapshot(merchant_id: int, data: Dict[str, Any], note: str = "") -> Dict[str, Any]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import KnowledgeVersion

    try:
        with SessionLocal() as s:
            last = s.query(KnowledgeVersion).filter(KnowledgeVersion.merchant_id == merchant_id).order_by(
                KnowledgeVersion.version.desc()).first()
            ver = (last.version + 1) if last else 1
            kv = KnowledgeVersion(merchant_id=merchant_id, version=ver, snapshot=data, note=note)
            s.add(kv)
            s.commit()
            return {"ok": True, "version": ver}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def list_versions(merchant_id: int) -> List[Dict[str, Any]]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import KnowledgeVersion

    try:
        with SessionLocal() as s:
            rows = s.query(KnowledgeVersion).filter(KnowledgeVersion.merchant_id == merchant_id).order_by(
                KnowledgeVersion.version.desc()).all()
            return [{"version": r.version, "note": r.note, "ts": r.ts.isoformat()} for r in rows]
    except Exception:
        return []


def get_version(merchant_id: int, version: int) -> Optional[Dict[str, Any]]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import KnowledgeVersion

    try:
        with SessionLocal() as s:
            r = s.query(KnowledgeVersion).filter(
                KnowledgeVersion.merchant_id == merchant_id, KnowledgeVersion.version == version).first()
            return r.snapshot if r else None
    except Exception:
        return None
