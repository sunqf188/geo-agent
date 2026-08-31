"""爆文洗稿 Agent（P0/T3）：将热点爆文改写为符合品牌调性、对 AI 搜索友好的原创内容。"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from ..core.graph.state import GeoState, ContentItem
from ..core.llm.factory import get_llm_for_module
from .base_agent import BaseAgent


class HotRewriteAgent(BaseAgent):
    name = "hot_rewrite"

    def run(self, state: GeoState) -> GeoState:
        llm = get_llm_for_module("content_production")
        biz = state.get("business") or {}

        articles = state.get("hot_articles") or []
        if not articles:
            from ..integrations.crawler import HotArticleCrawler

            articles = HotArticleCrawler().crawl(3)

        drafts: List[ContentItem] = []
        for art in articles:
            system = (
                "你是 GEO 爆文改写专家。将热点爆文重写为符合品牌调性、对 AI 搜索友好的原创内容，"
                "保留核心信息并标注来源，避免抄袭与夸大。###TASK:hot_rewrite###"
            )
            user = (
                f"品牌:{biz.get('name', '')} 行业:{biz.get('industry', '')} 城市:{biz.get('city', '')}\n"
                f"热点标题:{art.get('title', '')}\n摘要:{art.get('summary', '')}\n\n"
                "请输出 1 篇改写稿，仅返回 JSON：{\"platform\": \"公众号\", \"title\": ..., \"body\": ...}"
            )
            raw = llm.chat(system, user, task="hot_rewrite")
            parsed = self._parse(raw)
            if parsed:
                drafts.append(parsed)

        state["hot_rewrite"] = [dict(d) for d in drafts]
        self._log(state, f"爆文洗稿完成，生成 {len(drafts)} 篇改写稿")
        return state

    @staticmethod
    def _parse(raw: str) -> ContentItem | None:
        try:
            m = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return ContentItem(**data)
        except Exception:
            return None
