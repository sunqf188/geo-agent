"""G10-F：系统健康监控端点。

白皮书要求「平台系统健康监控总览」。当前仅有 /healthz 存活探针。
本模块提供 CPU/内存/磁盘/DB 连接等系统级指标。
"""
from __future__ import annotations

import os
import platform
import time
from datetime import datetime, timezone
from typing import Any, Dict


def get_system_health() -> Dict[str, Any]:
    """获取系统健康指标。"""
    health: Dict[str, Any] = {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": platform.system(),
        "python_version": platform.python_version(),
    }
    # CPU
    try:
        import psutil
        health["cpu"] = {
            "percent": psutil.cpu_percent(interval=0.1),
            "count": psutil.cpu_count(),
        }
        mem = psutil.virtual_memory()
        health["memory"] = {
            "total_mb": round(mem.total / 1024 / 1024),
            "used_mb": round(mem.used / 1024 / 1024),
            "percent": mem.percent,
        }
        disk = psutil.disk_usage("/")
        health["disk"] = {
            "total_gb": round(disk.total / 1024 / 1024 / 1024, 1),
            "used_gb": round(disk.used / 1024 / 1024 / 1024, 1),
            "percent": disk.percent,
        }
    except ImportError:
        health["cpu"] = {"percent": 0, "count": os.cpu_count() or 1, "note": "psutil not installed"}
        health["memory"] = {"percent": 0, "note": "psutil not installed"}
        health["disk"] = {"percent": 0, "note": "psutil not installed"}
    # DB 连接
    try:
        from ..core.db.engine import SessionLocal
        start = time.time()
        with SessionLocal() as s:
            s.execute("SELECT 1")
        health["database"] = {"status": "ok", "latency_ms": round((time.time() - start) * 1000, 2)}
    except Exception as e:
        health["database"] = {"status": "error", "error": str(e)[:200]}
        health["status"] = "degraded"
    # 工作进程
    try:
        from ..core.dispatch import get_worker
        w = get_worker()
        health["worker"] = {"running": w._thread.is_alive() if w._thread else False}
    except Exception:
        health["worker"] = {"running": False}
    # 调度器
    try:
        from ..core.scheduler import get_scheduler
        s = get_scheduler()
        health["scheduler"] = {"running": s._thread.is_alive() if s._thread else False}
    except Exception:
        health["scheduler"] = {"running": False}
    return health
