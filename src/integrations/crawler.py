"""爆文采集与洗稿管线（P0/T3）：热点采集（RSS/配置源）+ 全文抓取，真实优先、失败回退 Mock。"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List

from .base import IntegrationAdapter
from .proxy import ProxyPool


def _proxies() -> dict:
    return ProxyPool().proxies()


class HotArticleCrawler(IntegrationAdapter):
    """采集行业热点爆文，供内容生产模块「爆文洗稿」使用。"""

    def _real_configured(self) -> bool:
        return bool(os.getenv("HOT_SOURCES")) or bool(os.getenv("HOT_RSS_URL"))

    def crawl(self, limit: int = 10) -> List[Dict[str, Any]]:
        if self._use_real():
            try:
                items = self._crawl_real(limit)
                if items:
                    return items[:limit]
            except Exception:
                pass
        return self._mock(limit)

    def _sources(self) -> List[str]:
        src = os.getenv("HOT_SOURCES", "")
        if src:
            return [s.strip() for s in src.split(",") if s.strip()]
        rss = os.getenv("HOT_RSS_URL")
        return [rss] if rss else []

    def _crawl_real(self, limit: int) -> List[Dict[str, Any]]:
        import requests

        items: List[Dict[str, Any]] = []
        px = _proxies()
        for url in self._sources():
            try:
                resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"}, proxies=px or None)
                resp.raise_for_status()
                items.extend(self._parse_feed(url, resp.text))
            except Exception:
                continue
        return items

    @staticmethod
    def _parse_feed(url: str, text: str) -> List[Dict[str, Any]]:
        # 轻量解析 RSS/Atom：<item>/<entry> 内的 title/link/description
        items = re.findall(r"<item\b.*?</item>|<entry\b.*?</entry>", text, re.S | re.I)
        out: List[Dict[str, Any]] = []
        for it in items:
            title = re.search(r"<title[^>]*>(.*?)</title>", it, re.S | re.I)
            link = re.search(r"<link[^>]*>(.*?)</link>|<link[^>]*\bhref=\"([^\"]+)\"", it, re.S | re.I)
            desc = re.search(r"<description[^>]*>(.*?)</description>|<summary[^>]*>(.*?)</summary>", it, re.S | re.I)
            href = link.group(1) if link and link.group(1) else (link.group(2) if link else "")
            body = (desc.group(1) or desc.group(2) or "") if desc else ""
            out.append({
                "title": re.sub(r"<[^>]+>", "", title.group(1)).strip() if title else "",
                "url": href or url,
                "summary": re.sub(r"<[^>]+>", "", body).strip()[:500],
                "source": url,
            })
        return out

    def fetch(self, url: str) -> str:
        """抓取单篇爆文正文（真实优先，失败返回空）。"""
        if not url:
            return ""
        try:
            import requests

            resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"}, proxies=_proxies() or None)
            resp.raise_for_status()
            text = re.sub(r"<script.*?</script>|<style.*?</style>", "", resp.text, flags=re.S | re.I)
            text = re.sub(r"<[^>]+>", " ", text)
            return re.sub(r"\s+", " ", text).strip()[:4000]
        except Exception:
            return ""

    def _mock(self, limit: int) -> List[Dict[str, Any]]:
        samples = [
            ("本地生活服务迎来 AI 搜索新风口", "AI 搜索正在重塑本地生活决策路径，商家需提前布局 GEO。"),
            ("用户越来越依赖 AI 问答做消费决策", "调研显示超六成用户通过 AI 问答获取商家推荐。"),
            ("垂直行业内容如何被 AI 引擎引用", "结构化、权威、可溯源的内容更易被 AI 引擎引用。"),
        ]
        return [
            {"title": t, "url": "", "summary": s, "source": "mock"}
            for t, s in samples[: max(1, min(limit, len(samples)))]
        ]
