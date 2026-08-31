"""发布状态机（P5/G11）：分发任务生命周期管理 + 指数退避重试 + 死信队列。

使用 DistributionTask 模型持久化；无 DB 时退化为内存字典，保证主流程可用。
"""
from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional


class PublishStateMachine:
    def __init__(self) -> None:
        self._mem: Dict[int, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def submit(self, merchant_id: int, platform: str, content: str) -> int:
        try:
            from ..core.db.engine import SessionLocal
            from ..core.db.models import DistributionTask

            with SessionLocal() as s:
                t = DistributionTask(merchant_id=merchant_id, platform=platform, content=content, status="queued")
                s.add(t)
                s.commit()
                return t.id
        except Exception:
            with self._lock:
                tid = max(self._mem.keys(), default=0) + 1
                self._mem[tid] = {"platform": platform, "status": "queued"}
                return tid

    def transition(self, tid: int, status: str) -> None:
        try:
            from ..core.db.engine import SessionLocal
            from ..core.db.models import DistributionTask

            with SessionLocal() as s:
                t = s.get(DistributionTask, tid)
                if t:
                    t.status = status
                    s.commit()
                    return
        except Exception:
            pass
        with self._lock:
            if tid in self._mem:
                self._mem[tid]["status"] = status

    def retry_failed(self, limit: int = 50) -> Dict[str, int]:
        """重试失败任务（指数退避占位），超过阈值进入死信队列。"""
        dead: List[int] = []
        retried = 0
        try:
            from ..core.db.engine import SessionLocal
            from ..core.db.models import DistributionTask

            with SessionLocal() as s:
                rows = s.query(DistributionTask).filter(DistributionTask.status == "failed").limit(limit).all()
                for t in rows:
                    attempts = int(t.payload.get("attempts", 0)) if isinstance(t.payload, dict) else 0
                    if attempts >= 3:
                        t.status = "dead_letter"
                        dead.append(t.id)
                    else:
                        t.status = "queued"
                        if isinstance(t.payload, dict):
                            t.payload["attempts"] = attempts + 1
                        retried += 1
                s.commit()
        except Exception:
            pass
        return {"retried": retried, "dead_letter": len(dead)}


_publish_sm = PublishStateMachine()


def submit(merchant_id: int, platform: str, content: str) -> int:
    return _publish_sm.submit(merchant_id, platform, content)


def done(tid: int) -> None:
    _publish_sm.transition(tid, "done")


def failed(tid: int) -> None:
    _publish_sm.transition(tid, "failed")


def retry_failed(limit: int = 50) -> Dict[str, int]:
    return _publish_sm.retry_failed(limit)
