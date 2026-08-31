"""合规检测接口（P7-F/4.4.3 + P9-C 合规风控增强）。

- /platform           平台特定合规 + 抄袭检测
- /precheck           发布前合规闸门（返回是否拦截 + 原因）
- /rules             租户级合规规则 CRUD（管理/扫描）
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, Query
from pydantic import BaseModel

from .deps import require

router = APIRouter(prefix="/api/v1/compliance", tags=["合规检测"])


class PCheckIn(BaseModel):
    platform: str = ""
    text: str = ""


@router.post("/platform", summary="平台特定合规 + 抄袭检测")
def platform_check(c: PCheckIn, _: str = require("campaign:run")):
    from ...services.compliance import platform_check as pc

    return pc(c.platform, c.text)


@router.post("/precheck", summary="发布前合规闸门")
def precheck(c: PCheckIn, user: Dict[str, Any] = require("compliance:scan"),
             merchant_id: int = Query(0)):
    from ...services.compliance import precheck_publish

    tid = user.get("tenant_id") if isinstance(user, dict) else None
    return precheck_publish(c.platform, c.text, tenant_id=tid, merchant_id=merchant_id)


class RuleIn(BaseModel):
    name: str = ""
    rtype: str = "word"  # word/regex
    pattern: str = ""
    level: str = "mid"   # low/mid/high
    action: str = "warn"  # warn/block
    enabled: bool = True


@router.get("/rules", summary="列出合规规则")
def list_rules(_: str = require("compliance:scan"), merchant_id: int = Query(0),
               tenant_id: int | None = Query(None)):
    from ...services.compliance_rules import list_rules

    return {"rules": list_rules(tenant_id=tenant_id, merchant_id=merchant_id)}


@router.post("/rules", summary="新建合规规则")
def create_rule(r: RuleIn, user: Dict[str, Any] = require("compliance:manage"),
                merchant_id: int = Query(0), tenant_id: int | None = Query(None)):
    from ...services.compliance_rules import create_rule

    tid = tenant_id if tenant_id is not None else (user.get("tenant_id") if isinstance(user, dict) else None)
    rid = create_rule(tid, merchant_id, r.name, r.rtype, r.pattern, r.level, r.action)
    return {"rule_id": rid}


@router.put("/rules/{rule_id}", summary="更新合规规则")
def update_rule(rule_id: int, r: RuleIn, _: str = require("compliance:manage")):
    from ...services.compliance_rules import update_rule

    ok = update_rule(rule_id, name=r.name, rtype=r.rtype, pattern=r.pattern,
                     level=r.level, action=r.action, enabled=r.enabled)
    return {"ok": ok}


@router.delete("/rules/{rule_id}", summary="删除合规规则")
def delete_rule(rule_id: int, _: str = require("compliance:manage")):
    from ...services.compliance_rules import delete_rule

    return {"ok": delete_rule(rule_id)}
