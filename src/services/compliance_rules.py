"""租户级合规规则服务（P9-C2）：敏感词/正则规则的热更新管理 + 分级处置。

- 规则按 (tenant_id, merchant_id) 作用域生效；platform 内置规则以 is_system 标记。
- 评估文本时返回命中的规则、最高风险等级与是否需拦截（action=block）。
- 所有 DB 失败均安全降级（无规则时视为通过），不影响主流程。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ..core.db.engine import SessionLocal
from ..core.db.models import ComplianceRule

_SYSTEM_RULES: List[Dict[str, Any]] = [
    {"name": "广告法极限词", "rtype": "word", "pattern": "国家级", "level": "high", "action": "block"},
    {"name": "广告法极限词", "rtype": "word", "pattern": "第一品牌", "level": "high", "action": "block"},
    {"name": "虚假承诺", "rtype": "word", "pattern": "100%有效", "level": "high", "action": "block"},
    {"name": "引流外链-抖音", "rtype": "word", "pattern": "加微信", "level": "mid", "action": "warn"},
    {"name": "引流外链-小红书", "rtype": "word", "pattern": "淘宝", "level": "mid", "action": "warn"},
]


def _scope(tenant_id: Optional[int], merchant_id: int) -> List[ComplianceRule]:
    rows: List[ComplianceRule] = []
    try:
        with SessionLocal() as s:
            q = s.query(ComplianceRule).filter(
                ComplianceRule.merchant_id.in_([0, merchant_id]),
                ComplianceRule.enabled.is_(True),
            )
            if tenant_id is not None:
                q = q.filter(ComplianceRule.tenant_id.in_([None, tenant_id]))
            else:
                q = q.filter(ComplianceRule.tenant_id.is_(None))
            rows = q.all()
    except Exception:
        pass
    return rows


def seed_system_rules(tenant_id: Optional[int] = None) -> int:
    """写入平台内置默认规则（幂等：同名同 pattern 不重复）。"""
    n = 0
    try:
        with SessionLocal() as s:
            for r in _SYSTEM_RULES:
                exists = (
                    s.query(ComplianceRule)
                    .filter_by(pattern=r["pattern"], is_system=True, merchant_id=0)
                    .first()
                )
                if exists:
                    continue
                s.add(
                    ComplianceRule(
                        tenant_id=tenant_id, merchant_id=0, name=r["name"], rtype=r["rtype"],
                        pattern=r["pattern"], level=r["level"], action=r["action"],
                        is_system=True,
                    )
                )
                n += 1
            s.commit()
    except Exception:
        pass
    return n


def list_rules(tenant_id: Optional[int] = None, merchant_id: int = 0) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in _scope(tenant_id, merchant_id):
        out.append({
            "id": r.id, "name": r.name, "rtype": r.rtype, "pattern": r.pattern,
            "level": r.level, "action": r.action, "enabled": r.enabled,
            "is_system": r.is_system, "tenant_id": r.tenant_id, "merchant_id": r.merchant_id,
        })
    return out


def create_rule(tenant_id: Optional[int], merchant_id: int, name: str, rtype: str,
                pattern: str, level: str = "mid", action: str = "warn") -> int:
    rtype = rtype if rtype in ("word", "regex") else "word"
    level = level if level in ("low", "mid", "high") else "mid"
    action = action if action in ("warn", "block") else "warn"
    with SessionLocal() as s:
        r = ComplianceRule(
            tenant_id=tenant_id, merchant_id=merchant_id, name=name, rtype=rtype,
            pattern=pattern, level=level, action=action, enabled=True, is_system=False,
        )
        s.add(r)
        s.commit()
        return r.id


def update_rule(rule_id: int, **fields) -> bool:
    allowed = {"name", "rtype", "pattern", "level", "action", "enabled"}
    with SessionLocal() as s:
        r = s.get(ComplianceRule, rule_id)
        if not r:
            return False
        for k, v in fields.items():
            if k in allowed and v is not None:
                setattr(r, k, v)
        s.commit()
        return True


def delete_rule(rule_id: int) -> bool:
    with SessionLocal() as s:
        r = s.get(ComplianceRule, rule_id)
        if not r:
            return False
        s.delete(r)
        s.commit()
        return True


def evaluate(text: str, tenant_id: Optional[int] = None, merchant_id: int = 0) -> Dict[str, Any]:
    """评估文本命中规则，返回 {hits, max_level, blocked, risk}。"""
    text = text or ""
    hits: List[Dict[str, Any]] = []
    max_level = "low"
    blocked = False
    order = {"low": 0, "mid": 1, "high": 2}
    for r in _scope(tenant_id, merchant_id):
        try:
            if r.rtype == "regex":
                matched = re.search(r.pattern, text) is not None
            else:
                matched = r.pattern != "" and r.pattern in text
        except Exception:
            matched = False
        if matched:
            hits.append({"rule": r.name, "pattern": r.pattern, "level": r.level, "action": r.action})
            if order.get(r.level, 0) > order.get(max_level, 0):
                max_level = r.level
            if r.action == "block":
                blocked = True
    risk = "high" if blocked else (max_level if hits else "low")
    return {"hits": hits, "max_level": max_level, "blocked": blocked, "risk": risk}
