"""闭环飞轮（P5/T5.5）：监测 → 自动归因 → 内容生产，自动驱动下一轮优化。"""
from __future__ import annotations

from typing import Any, Dict

from ..core.dispatch import get_hub


def run_flywheel(merchant_id: int = 1) -> Dict[str, Any]:
    """执行一轮闭环：监测评估 → 洞察拓词 → 内容再生产 → 自动分发（含归因优化）。"""
    hub = get_hub()
    monitoring = hub.run_module("monitoring", {"action": "report"})
    insight = hub.run_module("insight_strategy", {"action": "expand_keywords"})
    attribution = hub.run_module("optimization", {"action": "auto_attribution"})
    production = hub.run_module("content_production", {"action": "create_content"})
    distribution = hub.run_module("distribution", {"action": "one_click_distribute"})
    return {
        "merchant_id": merchant_id,
        "monitoring": monitoring.get("result"),
        "insight": insight.get("result"),
        "attribution": attribution.get("result"),
        "production": production.get("result"),
        "distribution": distribution.get("result"),
    }
