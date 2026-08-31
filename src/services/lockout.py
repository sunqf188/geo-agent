"""登录暴力破解防护（P9-C4）：按账号维度记录失败次数，超阈值锁定一段时间。

- 默认 5 次失败（15 分钟内）锁定 15 分钟（可用环境变量微调）。
- 进程内存储（演示/单机）；生产可替换为 Redis 共享存储，接口不变。
"""
from __future__ import annotations

import os
import threading
import time
from typing import Tuple

_MAX_FAILS = int(os.getenv("LOGIN_MAX_FAILS", "5"))
_WINDOW = int(os.getenv("LOGIN_LOCK_WINDOW", "900"))   # 失败计数窗口（秒）
_LOCK_SECONDS = int(os.getenv("LOGIN_LOCK_SECONDS", "900"))  # 锁定时长（秒）

_FAILED: dict[str, list[float]] = {}
_lock = threading.Lock()


def _trim(username: str, now: float) -> None:
    _FAILED[username] = [t for t in _FAILED.get(username, []) if now - t < _WINDOW]


def is_locked(username: str) -> Tuple[bool, int]:
    """返回 (是否锁定, 剩余秒数)。"""
    now = time.time()
    with _lock:
        _trim(username, now)
        fails = _FAILED.get(username, [])
        if len(fails) >= _MAX_FAILS:
            oldest = fails[0]
            remain = int(_LOCK_SECONDS - (now - oldest))
            return True, max(0, remain)
        return False, 0


def register_failure(username: str) -> None:
    now = time.time()
    with _lock:
        _trim(username, now)
        _FAILED.setdefault(username, []).append(now)


def register_success(username: str) -> None:
    with _lock:
        _FAILED.pop(username, None)
