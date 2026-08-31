"""智能发布调度策略（P3/I，模块四）：根据平台规则与时段权重产出发布时间/频率/平台组合。"""
from __future__ import annotations

from typing import Any, Dict, List

_TIME_SLOTS = ["08:00-10:00", "12:00-14:00", "18:00-21:00", "21:00-23:00"]
_PLATFORM_WEIGHT = {"小红书": 0.3, "抖音": 0.25, "知乎": 0.2, "微信": 0.15, "官网博客": 0.1}


def plan_schedule(contents: List[Dict[str, Any]], strategy: str = "balanced") -> Dict[str, Any]:
    platforms = [c.get("platform") for c in contents if c.get("platform")]
    unique = list(dict.fromkeys(platforms)) or list(_PLATFORM_WEIGHT.keys())
    if strategy == "burst":
        slots = _TIME_SLOTS[:1]
    elif strategy == "spread":
        slots = _TIME_SLOTS
    else:  # balanced
        slots = _TIME_SLOTS[:2]
    mix = {p: round(_PLATFORM_WEIGHT.get(p, 0.1), 2) for p in unique}
    return {
        "strategy": strategy,
        "time_slots": slots,
        "frequency_per_day": len(slots),
        "platform_mix": mix,
        "platforms": unique,
    }
