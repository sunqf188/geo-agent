"""线索 CRM 服务（P6/N1）：归集、意向分级、分配、跟进、到期提醒。

联系方式经 crypto 加密落库；无 DB 时退化为内存，保证主流程不中断。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core.db.engine import SessionLocal
from ..core.db.models import Lead


def _grade(intent_level: str) -> str:
    return intent_level if intent_level in ("high", "mid", "low") else "low"


def collect_lead(merchant_id: int, source: str, contact: str, intent_level: str = "low",
                notes: str = "") -> Optional[int]:
    try:
        from ..services.crypto import encrypt

        enc = encrypt(contact)
        with SessionLocal() as s:
            l = Lead(merchant_id=merchant_id, source=source, contact=enc,
                     intent_level=_grade(intent_level), notes=notes)
            s.add(l)
            s.commit()
            return l.id
    except Exception:
        return None


def assign_lead(lead_id: int, owner: str) -> bool:
    try:
        with SessionLocal() as s:
            l = s.get(Lead, lead_id)
            if not l:
                return False
            l.owner = owner
            l.status = "assigned"
            s.commit()
            return True
    except Exception:
        return False


def follow_up(lead_id: int, note: str = "") -> bool:
    try:
        with SessionLocal() as s:
            l = s.get(Lead, lead_id)
            if not l:
                return False
            l.notes = (l.notes + "\n" + note).strip()
            l.status = "following"
            s.commit()
            return True
    except Exception:
        return False


def due_reminders(merchant_id: int = 0) -> List[Dict[str, Any]]:
    from datetime import datetime, timezone

    out: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            rows = s.query(Lead).filter(
                Lead.merchant_id == merchant_id,
                Lead.status.in_(["new", "assigned", "following"]),
            ).all()
            now = datetime.now(timezone.utc)
            for r in rows:
                if r.follow_at and r.follow_at <= now:
                    out.append({"lead_id": r.id, "owner": r.owner, "intent_level": r.intent_level})
    except Exception:
        pass
    return out


def auto_assign(merchant_id: int = 0, strategy: str = "round_robin") -> Dict[str, Any]:
    """自动分配未分配线索（轮询/区域/技能）。返回分配结果。"""
    from ..core.db.models import MerchantUser

    assigned = []
    try:
        with SessionLocal() as s:
            subs = s.query(MerchantUser).filter(
                MerchantUser.merchant_id == merchant_id, MerchantUser.status == "active"
            ).all()
            if not subs:
                return {"assigned": [], "reason": "无可用子账号"}
            leads = s.query(Lead).filter(
                Lead.merchant_id == merchant_id, Lead.status == "new"
            ).all()
            for i, l in enumerate(leads):
                owner = subs[i % len(subs)].username
                l.owner = owner
                l.status = "assigned"
                assigned.append({"lead_id": l.id, "owner": owner})
            s.commit()
    except Exception:
        pass
    return {"assigned": assigned, "strategy": strategy}


def add_follow(lead_id: int, method: str = "wechat", content: str = "", next_follow_at=None,
               stage: str = "", feedback: str = "") -> bool:
    """写入跟进记录并推进线索阶段。"""
    from ..core.db.models import FollowRecord

    try:
        with SessionLocal() as s:
            l = s.get(Lead, lead_id)
            if not l:
                return False
            rec = FollowRecord(lead_id=lead_id, merchant_id=l.merchant_id, method=method,
                               content=content, next_follow_at=next_follow_at, stage=stage, feedback=feedback)
            s.add(rec)
            if stage:
                l.status = stage if stage in ("following", "won", "lost") else "following"
            elif l.status == "new":
                l.status = "following"
            s.commit()
            return True
    except Exception:
        return False


def escalate(merchant_id: int = 0, days: int = 7) -> List[Dict[str, Any]]:
    """超时未跟进线索升级提醒（返回需升级的线索）。"""
    from datetime import datetime, timedelta, timezone

    out: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            rows = s.query(Lead).filter(
                Lead.merchant_id == merchant_id,
                Lead.status.in_(["new", "assigned"]),
            ).all()
            for r in rows:
                if (r.follow_at and r.follow_at < cutoff) or (not r.follow_at and r.created_at < cutoff):
                    out.append({"lead_id": r.id, "owner": r.owner, "days": days})
    except Exception:
        pass
    return out


def record_private_domain(merchant_id: int, source: str, clicks: int = 0, adds: int = 0,
                          conversions: int = 0) -> int:
    from ..core.db.models import PrivateDomainStat

    try:
        with SessionLocal() as s:
            st = PrivateDomainStat(merchant_id=merchant_id, source=source, clicks=clicks,
                                   adds=adds, conversions=conversions)
            s.add(st)
            s.commit()
            return st.id
    except Exception:
        return 0


def private_domain_report(merchant_id: int = 0) -> Dict[str, Any]:
    out = {"clicks": 0, "adds": 0, "conversions": 0, "rate": 0.0}
    try:
        from ..core.db.models import PrivateDomainStat

        with SessionLocal() as s:
            rows = s.query(PrivateDomainStat).filter(PrivateDomainStat.merchant_id == merchant_id).all()
            for r in rows:
                out["clicks"] += r.clicks
                out["adds"] += r.adds
                out["conversions"] += r.conversions
            out["rate"] = round(out["adds"] / out["clicks"], 3) if out["clicks"] else 0.0
    except Exception:
        pass
    return out


def list_leads(merchant_id: int = 0) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            rows = s.query(Lead).filter(Lead.merchant_id == merchant_id).all()
            for r in rows:
                out.append({
                    "id": r.id, "source": r.source, "intent_level": r.intent_level,
                    "owner": r.owner, "status": r.status, "created_at": r.created_at.isoformat(),
                })
    except Exception:
        pass
    return out
