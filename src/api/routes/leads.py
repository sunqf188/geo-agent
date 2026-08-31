"""线索 CRM 接口（P6/N1）。"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel

from .deps import require, dashboard_scope, campaign_scope

router = APIRouter(prefix="/api/v1/leads", tags=["线索CRM"])


class LeadIn(BaseModel):
    merchant_id: int = 0
    source: str = "手动"
    contact: str = ""
    intent_level: str = "low"
    notes: str = ""


class AssignIn(BaseModel):
    lead_id: int
    owner: str = ""


class FollowIn(BaseModel):
    lead_id: int
    method: str = "wechat"  # phone/wechat/visit/other
    content: str = ""
    next_follow_at: str = ""  # ISO 时间
    stage: str = ""  # 阶段流转
    feedback: str = ""


@router.post("/collect", summary="归集线索")
def collect(l: LeadIn, mid: int = Depends(campaign_scope)):
    from ...services.crm import collect_lead

    return {"lead_id": collect_lead(mid, l.source, l.contact, l.intent_level, l.notes)}


@router.get("/list", summary="线索列表")
def list_leads(merchant_id: int = Depends(dashboard_scope)):
    from ...services.crm import list_leads

    return {"leads": list_leads(merchant_id)}


@router.post("/assign", summary="分配跟进人")
def assign(a: AssignIn, _: str = require("campaign:run")):
    from ...services.crm import assign_lead

    return {"ok": assign_lead(a.lead_id, a.owner)}


@router.post("/follow", summary="跟进记录（P7-E 含方式/下次跟进/阶段）")
def follow(f: FollowIn, _: str = require("campaign:run")):
    from ...services.crm import add_follow
    from datetime import datetime, timezone

    nxt = None
    if f.next_follow_at:
        try:
            nxt = datetime.fromisoformat(f.next_follow_at)
        except Exception:
            nxt = None
    return {"ok": add_follow(f.lead_id, method=f.method, content=f.content,
                             next_follow_at=nxt, stage=f.stage, feedback=f.feedback)}


@router.post("/auto-assign", summary="自动分配线索（轮询/区域/技能）")
def auto_assign(merchant_id: int = Depends(campaign_scope)):
    from ...services.crm import auto_assign

    return auto_assign(merchant_id, strategy="round_robin")


@router.get("/escalate", summary="超时未跟进升级提醒")
def escalate(merchant_id: int = Depends(dashboard_scope), days: int = 7):
    from ...services.crm import escalate

    return {"escalate": escalate(merchant_id, days)}


@router.get("/remind", summary="到期跟进提醒")
def remind(merchant_id: int = Depends(dashboard_scope)):
    from ...services.crm import due_reminders

    return {"due": due_reminders(merchant_id)}


@router.post("/private-domain", summary="私域引流效果上报")
def private_domain(m: dict = Body(default={}), mid: int = Depends(campaign_scope)):
    from ...services.crm import record_private_domain

    return {"ok": record_private_domain(mid, m.get("source", ""),
                                         int(m.get("clicks", 0)), int(m.get("adds", 0)),
                                         int(m.get("conversions", 0))) > 0}


@router.get("/private-domain/report", summary="私域引流统计")
def private_domain_report(merchant_id: int = Depends(dashboard_scope)):
    from ...services.crm import private_domain_report

    return private_domain_report(merchant_id)
