"""P4-E / 白皮书「多模态增强」：平台格式路由。

不同平台（小红书 / 抖音 / 公众号 / 官网）对内容结构、语气、标签有不同偏好，
本工具按平台把同一份素材重排为更贴合该平台的格式，提升各平台 AI 引用与触达。

G9-E：A/B 测试接入——支持同一内容生成多套变体并追踪效果。
"""
from __future__ import annotations

from typing import Any, Dict, List


_PLATFORM_STYLE = {
    "小红书": {"tone": "种草·第一人称体验", "tags": ["#干货", "#本地生活", "#避坑"], "max_len": 800},
    "抖音": {"tone": "口语·强钩子开场", "tags": ["#同城", "#探店"], "max_len": 400},
    "公众号": {"tone": "专业·结构化长文", "tags": ["#行业洞察"], "max_len": 2000},
    "官网": {"tone": "正式·SEO 友好", "tags": ["品牌", "服务"], "max_len": 1500},
    "百家号": {"tone": "权威·深度分析", "tags": ["#行业"], "max_len": 1500},
    "头条号": {"tone": "通俗·信息密度高", "tags": ["#干货"], "max_len": 1200},
}


def format_for_platform(platform: str, content: str, extra: Dict[str, Any] = None) -> Dict[str, Any]:
    style = _PLATFORM_STYLE.get(platform, {"tone": "通用", "tags": [], "max_len": 1000})
    text = (content or "").strip()
    if len(text) > style["max_len"]:
        text = text[: style["max_len"]] + "…"
    tags = (extra or {}).get("tags") or style["tags"]
    return {
        "platform": platform,
        "tone": style["tone"],
        "content": text,
        "tags": tags,
        "title_hint": (extra or {}).get("title", f"【{platform}】{text[:20]}"),
    }


def platforms() -> List[str]:
    return list(_PLATFORM_STYLE.keys())


# G9-E：A/B 测试变体生成
def generate_ab_variants(platform: str, content: str, count: int = 2) -> List[Dict[str, Any]]:
    """为同一内容生成 A/B 测试变体（不同语气/风格/长度）。"""
    from ..services.ab_test import create_experiment

    base = format_for_platform(platform, content)
    variants = []
    tones = ["专业严谨", "轻松活泼", "情感共鸣", "数据驱动"]
    for i in range(min(count, len(tones))):
        variant = dict(base)
        variant["tone"] = tones[i]
        variant["variant"] = f"variant_{chr(65 + i)}"
        variants.append(variant)
    if not variants:
        variants = [base]
    exp_id = create_experiment(f"{platform}_adaptation", [v.get("variant", "A") for v in variants])
    return {"experiment_id": exp_id, "platform": platform, "variants": variants}


def track_adaptation效果(exp_id: str, variant: str, value: int = 1) -> None:
    """记录适配变体的转化效果。"""
    from ..services.ab_test import record_conversion
    record_conversion(exp_id, variant, value)
