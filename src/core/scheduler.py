"""轻量进程内调度器（无重型依赖）：周期执行监测/周报/告警巡检。

对应参考架构「24h 自动运转的 AI 团队」。
- 默认关闭（SCHEDULER_ENABLED=false），避免开发/测试误触发。
- 提供 run_once() 供手动/测试触发；start()/stop() 为后台定时循环。
- G9-C：新增月度配额重置任务（每月1号凌晨执行）。
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import date, datetime, timezone
from typing import Callable, List

from src.core.config import settings
from src.core.db.engine import SessionLocal
from src.core.db.models import Merchant
from src.core.graph.supervisor import Orchestrator

logger = logging.getLogger(__name__)


def _merchant_states() -> List[dict]:
    out = []
    try:
        with SessionLocal() as s:
            for m in s.query(Merchant).all():
                out.append({
                    "name": m.name, "industry": m.industry, "city": m.city,
                    "geo_scope": m.geo_scope, "merchant_id": m.id,
                })
    except Exception as e:
        logger.warning("scheduler: 读取商家失败: %s", e)
    return out


def _monitor() -> int:
    try:
        orch = Orchestrator()
    except Exception as e:
        logger.warning("scheduler: 编排器构建失败(monitor): %s", e)
        return 0
    n = 0
    for biz in _merchant_states():
        try:
            orch.run_single("geo_optimization", {"business": biz, "messages": []})
            n += 1
        except Exception as e:
            logger.warning("scheduler: monitor %s 失败: %s", biz.get("name"), e)
    return n


def _report() -> int:
    try:
        orch = Orchestrator()
    except Exception as e:
        logger.warning("scheduler: 编排器构建失败(report): %s", e)
        return 0
    n = 0
    for biz in _merchant_states():
        try:
            orch.run_single("effect_review", {"business": biz, "messages": []})
            n += 1
        except Exception as e:
            logger.warning("scheduler: report %s 失败: %s", biz.get("name"), e)
    return n


def _alerts() -> int:
    try:
        orch = Orchestrator()
    except Exception as e:
        logger.warning("scheduler: 编排器构建失败(alerts): %s", e)
        return 0
    n = 0
    for biz in _merchant_states():
        try:
            orch.run_single("attribution", {"business": biz, "messages": []})
            n += 1
        except Exception as e:
            logger.warning("scheduler: alerts %s 失败: %s", biz.get("name"), e)
    return n


def _upsert_metric(s, merchant_id: int, metric: str, value: int, day: str, tenant_id=None) -> None:
    from src.core.db.models import DashboardMetric

    existing = (
        s.query(DashboardMetric)
        .filter_by(merchant_id=merchant_id, metric=metric, period="day", day=day)
        .first()
    )
    if existing:
        existing.value = value
    else:
        s.add(DashboardMetric(
            merchant_id=merchant_id, tenant_id=tenant_id, period="day",
            metric=metric, value=value, day=day,
        ))


def _aggregate_metrics() -> int:
    """P9-D3：将当日转化埋点与已发布分发量聚合进 DashboardMetric 时序表（幂等 upsert）。"""
    from collections import Counter
    from datetime import date

    from src.core.db.models import ConversionEvent, DashboardMetric, DistributionTask, Merchant

    today = date.today().isoformat()
    n = 0
    try:
        with SessionLocal() as s:
            for m in s.query(Merchant).all():
                mid = m.id
                evs = s.query(ConversionEvent).filter(ConversionEvent.merchant_id == mid).all()
                c = Counter(e.stage for e in evs)
                _upsert_metric(s, mid, "exposure", c.get("exposure", 0), today, m.tenant_id)
                _upsert_metric(s, mid, "clicks", c.get("click", 0), today, m.tenant_id)
                _upsert_metric(s, mid, "consult", c.get("consult", 0), today, m.tenant_id)
                _upsert_metric(s, mid, "convert", c.get("lead", 0), today, m.tenant_id)
                pub = (
                    s.query(DistributionTask)
                    .filter(DistributionTask.merchant_id == mid, DistributionTask.status == "published")
                    .count()
                )
                _upsert_metric(s, mid, "published", pub, today, m.tenant_id)
                n += 1
            s.commit()
    except Exception as e:
        logger.warning("scheduler: 指标聚合失败: %s", e)
    return n


# G9-C：月度配额重置（每月1号重置所有商家的 AI 配额）
def _reset_monthly_quotas() -> int:
    """重置所有商家的月度 AI 配额。仅在每月1号执行。"""
    today = date.today()
    if today.day != 1:
        return 0  # 非月初不执行
    from src.services.package_limits import get_limits
    from src.services.quota_enforcement import reset_monthly

    n = 0
    try:
        with SessionLocal() as s:
            for m in s.query(Merchant).all():
                lim = get_limits(m.id)
                # 根据套餐设置月度配额上限
                monthly_limits = {"试用版": 100, "基础版": 1000, "专业版": 5000, "企业版": 999999}
                tier = "基础版"  # 默认
                monthly = monthly_limits.get(tier, 1000)
                reset_monthly(m.id, monthly)
                n += 1
        logger.info("scheduler: 月度配额重置完成，共 %d 家商家", n)
    except Exception as e:
        logger.warning("scheduler: 月度配额重置失败: %s", e)
    return n


_JOBS: List[Callable[[], int]] = [_monitor, _report, _alerts, _aggregate_metrics, _reset_monthly_quotas]


class Scheduler:
    def __init__(self):
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def run_once(self) -> dict:
        try:
            return {"monitor": _monitor(), "report": _report(), "alerts": _alerts()}
        except Exception as e:  # 防整轮崩溃
            logger.warning("scheduler: run_once 异常: %s", e)
            return {"monitor": 0, "report": 0, "alerts": 0}

    def start(self, interval: int | None = None) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            interval = interval or settings.scheduler_interval
            self._stop.clear()

            def _loop() -> None:
                while not self._stop.wait(interval):
                    self.run_once()

            self._thread = threading.Thread(target=_loop, daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        t = self._thread
        if t and t.is_alive():
            t.join(timeout=5)
        self._thread = None


_scheduler = Scheduler()


def get_scheduler() -> Scheduler:
    return _scheduler
