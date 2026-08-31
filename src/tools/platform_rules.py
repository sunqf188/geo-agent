"""跨平台规则自适应引擎（P2/T1）：各平台内容规则表，支持热更新（JSON 配置）。

- PLATFORM_RULES 默认规则表；可通过环境变量 PLATFORM_RULES_JSON 或文件热更新。
- adapt_for_platform(platform, content) 按规则裁剪/调性化，供分发环节自动适配。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

PLATFORM_RULES: Dict[str, Dict[str, Any]] = {
    "豆包": {"max_len": 1500, "tone": "通用友好", "hashtag": False},
    "DeepSeek": {"max_len": 2000, "tone": "理性专业", "hashtag": False},
    "通义千问": {"max_len": 1500, "tone": "通用友好", "hashtag": False},
    "Kimi": {"max_len": 2000, "tone": "长文理性", "hashtag": False},
    "文心一言": {"max_len": 1500, "tone": "通用友好", "hashtag": False},
    "腾讯元宝": {"max_len": 1500, "tone": "通用友好", "hashtag": False},
    "智谱": {"max_len": 2000, "tone": "理性专业", "hashtag": False},
    "混元": {"max_len": 1500, "tone": "通用友好", "hashtag": False},
    "小红书": {"max_len": 1000, "tone": "亲切种草", "emoji": True, "hashtag": True},
    "抖音": {"max_len": 300, "tone": "短平快", "emoji": True, "hashtag": True},
    "视频号": {"max_len": 400, "tone": "轻量种草", "emoji": True},
    "知乎": {"max_len": 3000, "tone": "专业理性", "hashtag": False},
    "公众号": {"max_len": 2000, "tone": "信任转化"},
    "微信": {"max_len": 2000, "tone": "信任转化"},
    "官网博客": {"max_len": 5000, "tone": "权威正式"},
    "百家号": {"max_len": 2000, "tone": "权威正式", "hashtag": False},
    "头条": {"max_len": 1500, "tone": "资讯实用", "hashtag": False},
    "网易": {"max_len": 1500, "tone": "资讯实用", "hashtag": False},
    "搜狐": {"max_len": 1500, "tone": "资讯实用", "hashtag": False},
    "企鹅号": {"max_len": 1500, "tone": "资讯实用", "hashtag": False},
    "微博": {"max_len": 500, "tone": "热点互动", "emoji": True},
    "B站": {"max_len": 800, "tone": "年轻化种草", "emoji": True, "hashtag": True},
    "雪球": {"max_len": 1500, "tone": "专业财经", "hashtag": False},
    "什么值得买": {"max_len": 800, "tone": "评测种草", "hashtag": True},
    "知乎想法": {"max_len": 600, "tone": "专业理性", "hashtag": False},
    "百度文库": {"max_len": 3000, "tone": "权威正式", "hashtag": False},
}


def reload_rules(source: str | None = None) -> Dict[str, Dict[str, Any]]:
    """热更新规则表：source 为 JSON 字符串或文件路径；为空则尝试读 PLATFORM_RULES_JSON。"""
    raw = source or os.getenv("PLATFORM_RULES_JSON")
    if not raw:
        return PLATFORM_RULES
    try:
        if os.path.exists(raw):
            with open(raw, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = json.loads(raw)
        PLATFORM_RULES.update(data)
    except Exception:
        pass
    return PLATFORM_RULES


def adapt_for_platform(platform: str, content: str) -> Dict[str, Any]:
    """按平台规则裁剪长度并标注调性/标签策略。"""
    rule = PLATFORM_RULES.get(platform, {"max_len": 2000, "tone": "通用"})
    text = content or ""
    max_len = int(rule.get("max_len", 2000))
    truncated = text[:max_len] if len(text) > max_len else text
    tags = ""
    if rule.get("hashtag"):
        tags = " #" + platform
    note = f"[{rule.get('tone', '通用')}风格]{tags}"
    return {
        "platform": platform,
        "text": truncated,
        "tone": rule.get("tone", "通用"),
        "truncated": len(text) > max_len,
        "note": note,
        "rule": rule,
    }


def register_platform(platform: str, rule: Dict[str, Any]) -> None:
    """运行时注册新平台画像（实现『新平台 48h 快速接入』）。"""
    PLATFORM_RULES[platform] = rule
