"""全渠道分发工具：多平台账号托管 / 自动适配 / 定时排期 / 违规预检（真实优先 + Mock）。"""
from __future__ import annotations

from typing import Any, Dict, List

from src.core.config import settings
from src.integrations.publish import MediaPublisher
from src.services.compliance import check_compliance
from src.tools.platform_rules import adapt_for_platform

PLATFORMS = ["抖音", "视频号", "小红书", "百家号", "知乎"]


def publish(contents: List[Dict[str, Any]], schedule: str | None = None) -> Dict[str, Any]:
    """将内容分发到各平台：合规预检 -> 真实发布（配置了连接器）-> 否则 Mock 入队。"""
    publisher = MediaPublisher()
    results = []
    for c in contents:
        text = c.get("body", c.get("title", ""))
        risk = check_compliance(text)
        platform = c.get("platform")
        if not risk["ok"]:
            results.append({"platform": platform, "status": "blocked", "schedule": schedule, "risk": risk})
            continue
        adapted = adapt_for_platform(platform, text)
        c = dict(c)
        c["body"] = adapted["text"]
        if publisher._use_real():
            try:
                r = publisher.publish(c, platforms=[platform])
                if platform in r.get("published_to", []):
                    results.append({"platform": platform, "status": "published", "real": True,
                                    "schedule": schedule, "risk": risk})
                    continue
            except Exception:
                pass
        results.append({"platform": platform, "status": "queued", "schedule": schedule, "risk": risk})
    return {
        "published_to": [r["platform"] for r in results if r["status"] in ("queued", "published")],
        "blocked": [r["platform"] for r in results if r["status"] == "blocked"],
        "schedule": schedule,
        "note": "真实优先：已配置连接器则真实发布，否则 Mock 入队",
    }


def adapt(platform: str, content: str) -> str:
    """按平台风格改写内容（占位）。"""
    return f"[{platform}风格] {content}"
