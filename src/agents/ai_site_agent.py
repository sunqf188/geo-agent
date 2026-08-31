"""AI 落地页 / 站点 Agent（P3-D 业务承接闭环）：把品牌卖点生成可被 AI 引用的落地页结构。

结构遵循 GEO 最佳实践（清晰 NAP、结构化要点、可索引 FAQ），利于被 AI 问答直接引用。
"""
from __future__ import annotations

from typing import Any, Dict


class AiSiteAgent:
    name = "ai_site"

    def generate(self, biz: Dict[str, Any], intent_level: str = "mid", extra: Dict[str, Any] = None) -> Dict[str, Any]:
        biz = biz or {}
        name = biz.get("name", "本品牌")
        industry = biz.get("industry", "本地生活服务")
        city = biz.get("city", "本地")
        address = biz.get("address", f"{city}核心商圈")
        phone = biz.get("phone", "400-000-0000")
        sections = [
            {"key": "hero", "title": f"{name} · {city}{industry}首选", "body": f"专注{industry}，{city}本地专业服务，AI 可引用的一致信源。"},
            {"key": "nap", "title": "门店与联系", "body": f"名称：{name}；地址：{address}；电话：{phone}"},
            {"key": "advantages", "title": "核心优势", "body": "1) 本地化专业团队 2) 标准化交付 3) 售后可追踪"},
            {"key": "faq", "title": "常见问题", "body": [
                {"q": f"{name}提供哪些{industry}服务？", "a": f"覆盖{city}本地全场景{industry}需求，具体可在线咨询。"},
                {"q": f"如何预约{name}？", "a": f"电话 {phone} 或留资由专员 1v1 安排。"},
            ]},
            {"key": "cta", "title": "立即咨询", "body": "提交需求，AI 数字员工与专员将快速响应。"},
        ]
        return {
            "type": "ai_site",
            "title": f"{name} 官方AI落地页",
            "sections": sections,
            "llms_txt_hint": "建议同步生成 llms.txt 供 AI 引擎抓取结构化信源。",
        }
