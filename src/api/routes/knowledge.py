"""RAG 知识库上传/查询接口。"""
from __future__ import annotations

import os
import tempfile

from fastapi import APIRouter, Depends, File, UploadFile

from ...core.rag.loader import load_document
from ...core.rag.retriever import retrieve
from ...core.rag.vectorstore import VectorStore
from ...integrations.docparse import parse_document
from ...memory.store import mark_knowledge
from ..schemas import KnowledgeUploadResponse
from .deps import require

router = APIRouter(prefix="/api/v1/knowledge", tags=["知识库"])

_ALLOWED_EXT = {".txt", ".md", ".pdf", ".docx", ".json", ".csv"}
_MAX_BYTES = 10 * 1024 * 1024  # 10MB


@router.post("/upload", response_model=KnowledgeUploadResponse, summary="上传知识库文档")
def upload(file: UploadFile = File(...), user: dict = require("campaign:run")):
    ext = os.path.splitext(file.filename or "doc.txt")[1].lower()
    if ext not in _ALLOWED_EXT:
        return KnowledgeUploadResponse(chunks=0, total=VectorStore().count())
    data = file.file.read()
    if len(data) > _MAX_BYTES:
        return KnowledgeUploadResponse(chunks=0, total=VectorStore().count())
    # G9-B：套餐层级门控——知识库容量检查
    merchant_id = user.get("merchant_id", 0)
    if merchant_id:
        from ...services.tier_gating import gate_kb_upload
        gate = gate_kb_upload(merchant_id, add_mb=len(data) / 1024 / 1024)
        if not gate["allowed"]:
            return {"error": gate["reason"], "tier": gate["tier"], "limit_mb": gate["limit_mb"]}
    # G9-A：配额扣减
    if merchant_id:
        from ...services.quota_enforcement import check_and_consume
        qr = check_and_consume(merchant_id, cost=1, action="kb_upload")
        if not qr["ok"]:
            return {"error": qr["reason"]}
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        docs = parse_document(tmp_path)
        count = VectorStore().add_documents(docs)
        mark_knowledge(count)
        return KnowledgeUploadResponse(chunks=count, total=VectorStore().count())
    finally:
        os.unlink(tmp_path)


@router.get("/query", summary="查询知识库")
def query(q: str, top_k: int = 4, user: dict = require("dashboard:view")):
    return {"query": q, "hits": retrieve(q, top_k=top_k)}


@router.get("/graph", summary="获取品牌知识图谱（实体/关系/FAQ/一致性）")
def graph(user: dict = require("dashboard:view")):
    from ...agents.modules.knowledge_asset import KnowledgeAssetModule

    return KnowledgeAssetModule().run_instruction({"action": "build_knowledge_graph"}).get("result", {})


@router.get("/prompts", summary="获取 Prompt 工程模板（按行业/平台）")
def prompts(industry: str = "", platform: str = "", user: dict = require("dashboard:view")):
    from ...core.prompt_library import get_template

    return {"industry": industry, "platform": platform, "template": get_template(industry, platform)}


# G9-D：知识分片编辑
@router.get("/chunks", summary="列出知识库分片")
def list_chunks(merchant_id: int = 0, folder: str = "", limit: int = 100, user: dict = require("dashboard:view")):
    from ...core.db.engine import SessionLocal
    from ...core.db.models import KnowledgeChunk

    try:
        with SessionLocal() as s:
            q = s.query(KnowledgeChunk).filter(KnowledgeChunk.merchant_id == merchant_id)
            if folder:
                q = q.filter(KnowledgeChunk.folder == folder)
            rows = q.limit(limit).all()
            return {"chunks": [{"id": r.id, "doc_name": r.doc_name, "chunk_index": r.chunk_index,
                                "text": r.text[:200], "edited": r.edited, "folder": r.folder} for r in rows]}
    except Exception:
        return {"chunks": []}


@router.post("/chunks/{chunk_id}/edit", summary="编辑知识库分片文本")
def edit_chunk(chunk_id: int, text: str = "", user: dict = require("campaign:run")):
    from ...core.db.engine import SessionLocal
    from ...core.db.models import KnowledgeChunk

    try:
        with SessionLocal() as s:
            c = s.get(KnowledgeChunk, chunk_id)
            if not c:
                return {"ok": False, "error": "分片不存在"}
            c.text = text
            c.edited = 1
            s.commit()
            return {"ok": True, "id": c.id, "text": c.text[:100]}
    except Exception as e:
        return {"ok": False, "error": str(e)}
