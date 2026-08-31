"""发布排期服务（P7-A/4.4.2）：队列 + 状态机 + 智能排期 + 多平台同时发布 + 重试。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from ..core.db.engine import SessionLocal
from ..core.db.models import DistributionTask

# 各平台流量高峰（Mock 推荐发布时间，小时）
_PEAK_HOURS = {
    "抖音": [12, 19, 21], "视频号": [12, 20], "小红书": [11, 21, 22],
    "百家号": [9, 15], "知乎": [10, 20], "微信公众号": [8, 18], "B站": [13, 20, 22], "快手": [12, 19, 21],
}


def smart_schedule(platform: str) -> str:
    """智能排期：推荐最近一个流量高峰时间（Mock）。"""
    now = datetime.now(timezone.utc)
    hours = _PEAK_HOURS.get(platform, [12, 19])
    for h in sorted(hours):
        cand = now.replace(hour=h % 24, minute=0, second=0, microsecond=0)
        if cand <= now:
            cand = cand + timedelta(days=1)
        return cand.isoformat()
    return (now + timedelta(hours=1)).isoformat()


def enqueue(content: str, platform: str, merchant_id: int = 0, schedule_at: Optional[str] = None, status: str = "queued") -> int:
    """入队一条发布任务；schedule_at 在未来则置为 scheduled。"""
    sa = None
    if schedule_at:
        try:
            sa = datetime.fromisoformat(schedule_at)
        except Exception:
            sa = None
    st = "scheduled" if sa else "queued"
    try:
        with SessionLocal() as s:
            t = DistributionTask(
                merchant_id=merchant_id, platform=platform, content=content,
                status=st, scheduled_at=sa,
            )
            s.add(t)
            s.commit()
            return t.id
    except Exception:
        return 0


def list_queue(merchant_id: int = 0, status: Optional[str] = None) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        with SessionLocal() as s:
            q = s.query(DistributionTask).filter(DistributionTask.merchant_id == merchant_id)
            if status:
                q = q.filter(DistributionTask.status == status)
            for r in q.order_by(DistributionTask.id.desc()).all():
                out.append({
                    "id": r.id, "platform": r.platform, "status": r.status,
                    "scheduled_at": r.scheduled_at.isoformat() if r.scheduled_at else None,
                    "error": r.error, "content": (r.content or "")[:80],
                })
    except Exception:
        pass
    return out


def process_queue(merchant_id: int = 0) -> Dict[str, int]:
    """处理到期/立即任务：调用真实优先发布适配，更新状态。"""
    from ..integrations.publish import MediaPublisher

    now = datetime.now(timezone.utc)
    done = failed = 0
    try:
        with SessionLocal() as s:
            rows = s.query(DistributionTask).filter(
                DistributionTask.merchant_id == merchant_id,
                DistributionTask.status.in_(["queued", "scheduled", "failed"]),
            ).all()
            pub = MediaPublisher()
            for r in rows:
                if r.status == "scheduled" and r.scheduled_at and r.scheduled_at > now:
                    continue
                # P9-C1：发布前合规闸门（命中拦截规则/平台引流词/抄袭则拒绝发布）
                from ..services.compliance import precheck_publish

                gate = precheck_publish(r.platform, r.content or "", merchant_id=merchant_id)
                if gate["blocked"]:
                    r.status = "failed"
                    r.error = "合规闸门拦截：" + "；".join(gate["reasons"])
                    failed += 1
                    continue
                res = pub.publish([{"platform": r.platform, "body": r.content}], schedule=None)
                ok = bool(res.get("results")) and all(x.get("status") in ("published", "queued") for x in res.get("results", []))
                if ok:
                    r.status = "published"
                    done += 1
                else:
                    r.status = "failed"
                    r.error = str(res.get("results", [{}])[0].get("risk", "发布失败")) if res.get("results") else "发布失败"
                    failed += 1
            s.commit()
    except Exception:
        pass
    return {"processed": done + failed, "published": done, "failed": failed}


def retry(task_id: int) -> bool:
    try:
        with SessionLocal() as s:
            r = s.get(DistributionTask, task_id)
            if not r:
                return False
            r.status = "queued"
            r.error = ""
            s.commit()
            return True
    except Exception:
        return False
