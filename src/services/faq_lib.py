"""商家标准问答库服务（P6/N3）：批量导入 + AI 引用统计。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def import_faq(merchant_id: int, items: List[Dict[str, str]], category: str = "") -> int:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import FaqItem

    try:
        with SessionLocal() as s:
            for it in items:
                s.add(FaqItem(merchant_id=merchant_id, question=it.get("q", ""),
                              answer=it.get("a", ""), category=category or it.get("category", "")))
            s.commit()
            return len(items)
    except Exception:
        return 0


def import_faq_excel(merchant_id: int, path: str) -> int:
    """从 Excel 模板批量导入问答（openpyxl 可选，缺则回退失败）。"""
    try:
        from openpyxl import load_workbook

        wb = load_workbook(path)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        items = []
        for row in rows[1:]:  # 跳过表头
            if row and row[0]:
                items.append({"q": str(row[0]), "a": str(row[1] or ""), "category": str(row[2] or "")})
        return import_faq(merchant_id, items)
    except Exception:
        return 0


def list_faq(merchant_id: int = 0, category: str = "") -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import FaqItem

        with SessionLocal() as s:
            q = s.query(FaqItem).filter(FaqItem.merchant_id == merchant_id)
            if category:
                q = q.filter(FaqItem.category == category)
            out = [{"id": r.id, "question": r.question, "answer": r.answer,
                    "category": r.category, "cite_count": r.cite_count} for r in q.all()]
    except Exception:
        pass
    return out


def inc_cite(question: str, by: int = 1) -> None:
    """AI 引用统计：某问题被 AI 引用时计数 +1。"""
    from ..core.db.engine import SessionLocal
    from ..core.db.models import FaqItem

    try:
        with SessionLocal() as s:
            row = s.query(FaqItem).filter(FaqItem.question == question).first()
            if row:
                row.cite_count += by
                s.commit()
    except Exception:
        pass
