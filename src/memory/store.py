"""运行期内存态存储（MVP 单租户演示用，生产应替换为数据库 + 多租户隔离）。"""
from __future__ import annotations

from typing import Any, Dict, Optional

STORE: Dict[str, Any] = {
    "business": None,          # BusinessProfile
    "last_state": None,        # 最近一次运行结果 GeoState
    "knowledge_loaded": False,
    "knowledge_count": 0,
}


def set_business(profile: Dict[str, Any]) -> None:
    STORE["business"] = profile


def get_business() -> Optional[Dict[str, Any]]:
    return STORE["business"]


def set_last_state(state: Dict[str, Any]) -> None:
    STORE["last_state"] = state


def get_last_state() -> Optional[Dict[str, Any]]:
    return STORE["last_state"]


def mark_knowledge(count: int) -> None:
    STORE["knowledge_loaded"] = count > 0
    STORE["knowledge_count"] = count
