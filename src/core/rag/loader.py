"""文档加载与分块：支持 txt / md / pdf / docx，图片暂以占位说明。"""
from __future__ import annotations

import re
from pathlib import Path


def load_document(path: str) -> list[dict]:
    """加载单个文件并返回分块后的文档列表 [{text, metadata}]。"""
    p = Path(path)
    ext = p.suffix.lower()
    if ext in (".txt", ".md"):
        text = p.read_text(encoding="utf-8", errors="ignore")
    elif ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(p))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    elif ext == ".docx":
        from docx import Document

        doc = Document(str(p))
        text = "\n".join(par.text for par in doc.paragraphs)
    elif ext in (".png", ".jpg", ".jpeg"):
        # P4-E：图片接入 OCR（PaddleOCR/云OCR/Mock 兜底），使图中品牌文字可进入 RAG
        try:
            from ...tools.ocr_tool import ocr

            text = ocr(str(p)).get("text", "")
        except Exception:
            text = ""
        if not text:
            text = f"[图片内容占位:{p.name}]"
    elif ext in (".html", ".htm"):
        # G6：HTML 文档经小模型 extraction 角色做 HTML→Markdown + 结构化抽取（脏活给小模型）
        raw = p.read_text(encoding="utf-8", errors="ignore")
        try:
            from ...services.small_tasks import extract_structured

            ex = extract_structured(raw, module_key="knowledge_asset")
            text = ex.get("markdown", raw)
            meta = {
                "source": str(p.name),
                "title": ex.get("title", ""),
                "meta_description": ex.get("meta_description", ""),
                "h1": ex.get("h1", ""),
                "h2": ex.get("h2", []),
                "keywords": ex.get("keywords", []),
                "extract_source": ex.get("source", "mock"),
            }
            chunks = _chunk(text)
            return [{"text": c, "metadata": meta} for c in chunks]
        except Exception:
            text = re.sub(r"<[^>]+>", "", raw)
    else:
        text = p.read_text(encoding="utf-8", errors="ignore")

    chunks = _chunk(text)
    return [{"text": c, "metadata": {"source": str(p.name)}} for c in chunks]


def _chunk(text: str, size: int = 500, overlap: int = 50) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - overlap
    return chunks
