"""PPT / 方案 Agent（P3-D 业务承接闭环）：将品牌与承接方案生成路演 PPT 大纲。"""
from __future__ import annotations

from typing import Any, Dict


class PptAgent:
    name = "ppt"

    def generate(self, biz: Dict[str, Any], intent_level: str = "mid", extra: Dict[str, Any] = None) -> Dict[str, Any]:
        biz = biz or {}
        name = biz.get("name", "本品牌")
        industry = biz.get("industry", "本地生活服务")
        city = biz.get("city", "本地")
        slides = [
            {"page": 1, "title": f"{name} · {city}{industry}解决方案", "points": ["品牌简介", "本地优势"]},
            {"page": 2, "title": "行业痛点", "points": [f"{industry}获客难", "AI 可见度不足", "线索承接断点"]},
            {"page": 3, "title": "我们的方案", "points": ["GEO/AEO 全链路优化", "数字员工 7x24 承接", "CRM 线索闭环"]},
            {"page": 4, "title": "落地路径", "points": ["AI 落地页+llms.txt", "私域+会议邀约", "数据复盘迭代"]},
            {"page": 5, "title": "合作权益", "points": ["专属承接 SLA", "效果对赌可选", "陪跑交付"]},
        ]
        return {"type": "ppt", "title": f"{name} 业务承接方案", "slides": slides}
