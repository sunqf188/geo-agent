"""G7 内容审稿工作流（草稿→审核→发布 + 版本回溯）：

- create_draft：创建草稿版本
- submit_for_review：提交审核（draft → in_review）
- approve / reject：审核通过/驳回
- publish：发布（approved → published）
- rollback：回退到历史版本
- list_versions：查看某篇文章全部版本
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from ..core.db.engine import SessionLocal, init_db
from ..core.db.models import ArticleVersion


def _new_article_id() -> str:
    return uuid.uuid4().hex[:16]


def create_draft(title: str, content: str, merchant_id: int = 0,
                 created_by: str = "", platform: str = "") -> Dict[str, Any]:
    """创建新文章草稿，返回创建的版本信息。"""
    init_db()
    aid = _new_article_id()
    with SessionLocal() as s:
        av = ArticleVersion(
            article_id=aid, version=1, title=title, content=content,
            status="draft", merchant_id=merchant_id, created_by=created_by,
            platform=platform,
        )
        s.add(av)
        s.commit()
        s.refresh(av)
        return _serialize(av)


def _get_latest(s, article_id: str) -> Optional[ArticleVersion]:
    return (s.query(ArticleVersion)
            .filter_by(article_id=article_id)
            .order_by(ArticleVersion.version.desc())
            .first())


def submit_for_review(article_id: str, editor: str = "") -> Dict[str, Any]:
    """提交审核：draft → in_review。"""
    init_db()
    with SessionLocal() as s:
        av = _get_latest(s, article_id)
        if not av:
            return {"error": "文章不存在"}
        if av.status not in ("draft", "rejected"):
            return {"error": f"当前状态 {av.status} 不能提交审核"}
        av.status = "in_review"
        if editor:
            av.created_by = editor
        s.commit()
        s.refresh(av)
        return _serialize(av)


def approve(article_id: str, reviewer: str = "", notes: str = "") -> Dict[str, Any]:
    """审核通过：in_review → approved。"""
    init_db()
    with SessionLocal() as s:
        av = _get_latest(s, article_id)
        if not av:
            return {"error": "文章不存在"}
        if av.status != "in_review":
            return {"error": f"当前状态 {av.status} 不能审核通过"}
        av.status = "approved"
        av.reviewer = reviewer
        av.review_notes = notes
        s.commit()
        s.refresh(av)
        return _serialize(av)


def reject(article_id: str, reviewer: str = "", notes: str = "") -> Dict[str, Any]:
    """审核驳回：in_review → rejected。"""
    init_db()
    with SessionLocal() as s:
        av = _get_latest(s, article_id)
        if not av:
            return {"error": "文章不存在"}
        if av.status != "in_review":
            return {"error": f"当前状态 {av.status} 不能驳回"}
        av.status = "rejected"
        av.reviewer = reviewer
        av.review_notes = notes
        s.commit()
        s.refresh(av)
        return _serialize(av)


def publish(article_id: str, platform: str = "") -> Dict[str, Any]:
    """发布：approved → published，记录发布时间。"""
    init_db()
    from datetime import datetime as _dt

    with SessionLocal() as s:
        av = _get_latest(s, article_id)
        if not av:
            return {"error": "文章不存在"}
        if av.status != "approved":
            return {"error": f"当前状态 {av.status} 不能发布"}
        av.status = "published"
        av.published_at = _dt.utcnow()
        if platform:
            av.platform = platform
        s.commit()
        s.refresh(av)
        return _serialize(av)


def rollback(article_id: str, target_version: int) -> Dict[str, Any]:
    """回退到历史版本：创建一个新版本，复制目标版本的内容。"""
    init_db()
    with SessionLocal() as s:
        target = (s.query(ArticleVersion)
                  .filter_by(article_id=article_id, version=target_version)
                  .first())
        if not target:
            return {"error": f"版本 {target_version} 不存在"}
        latest = _get_latest(s, article_id)
        new_ver = (latest.version + 1) if latest else 1
        av = ArticleVersion(
            article_id=article_id, version=new_ver,
            title=target.title, content=target.content,
            status="draft", merchant_id=target.merchant_id,
            created_by=target.created_by, platform=target.platform,
            review_notes=f"回退至版本 {target_version}",
        )
        s.add(av)
        s.commit()
        s.refresh(av)
        return _serialize(av)


def list_versions(article_id: str) -> List[Dict[str, Any]]:
    """列出某篇文章全部版本。"""
    init_db()
    with SessionLocal() as s:
        rows = (s.query(ArticleVersion)
                .filter_by(article_id=article_id)
                .order_by(ArticleVersion.version.asc())
                .all())
        return [_serialize(r) for r in rows]


def get_version(article_id: str, version: int) -> Optional[Dict[str, Any]]:
    init_db()
    with SessionLocal() as s:
        av = s.query(ArticleVersion).filter_by(article_id=article_id, version=version).first()
        return _serialize(av) if av else None


def _serialize(av: ArticleVersion) -> Dict[str, Any]:
    return {
        "id": av.id,
        "article_id": av.article_id,
        "version": av.version,
        "title": av.title,
        "content": av.content[:500],
        "status": av.status,
        "merchant_id": av.merchant_id,
        "created_by": av.created_by,
        "reviewer": av.reviewer,
        "review_notes": av.review_notes,
        "platform": av.platform,
        "published_at": av.published_at.isoformat() if av.published_at else None,
        "created_at": av.created_at.isoformat() if av.created_at else None,
    }
