"""G7 内容审稿工作流接口：草稿→审核→发布 + 版本回溯。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/editorial", tags=["内容审稿"])


class DraftIn(BaseModel):
    title: str
    content: str
    merchant_id: int = 0
    created_by: str = ""
    platform: str = ""


@router.post("/draft", summary="创建草稿")
def create_draft(c: DraftIn, _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.editorial import create_draft as _create

    return _create(c.title, c.content, merchant_id=c.merchant_id,
                   created_by=c.created_by, platform=c.platform)


@router.post("/{article_id}/submit", summary="提交审核")
def submit(article_id: str, editor: str = "", _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.editorial import submit_for_review

    return submit_for_review(article_id, editor=editor)


@router.post("/{article_id}/approve", summary="审核通过")
def approve(article_id: str, reviewer: str = "", notes: str = "", _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.editorial import approve

    return approve(article_id, reviewer=reviewer, notes=notes)


@router.post("/{article_id}/reject", summary="审核驳回")
def reject(article_id: str, reviewer: str = "", notes: str = "", _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.editorial import reject

    return reject(article_id, reviewer=reviewer, notes=notes)


@router.post("/{article_id}/publish", summary="发布")
def publish(article_id: str, platform: str = "", _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.editorial import publish

    return publish(article_id, platform=platform)


@router.post("/{article_id}/rollback", summary="回退到历史版本")
def rollback(article_id: str, target_version: int = Body(..., embed=True),
             _: str = require("dashboard:view")) -> Dict[str, Any]:
    from ...services.editorial import rollback

    return rollback(article_id, target_version)


@router.get("/{article_id}/versions", summary="查看全部版本")
def versions(article_id: str, _: str = require("dashboard:view")) -> List[Dict[str, Any]]:
    from ...services.editorial import list_versions

    return list_versions(article_id)
