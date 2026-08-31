"""调度器 测试（run_once 不依赖真实外部服务）。"""
from __future__ import annotations

from src.core.scheduler import Scheduler, get_scheduler


def test_run_once_no_error():
    s = Scheduler()
    res = s.run_once()
    assert set(res.keys()) == {"monitor", "report", "alerts"}
    assert all(isinstance(v, int) for v in res.values())


def test_singleton():
    assert get_scheduler() is get_scheduler()
