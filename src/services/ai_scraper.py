"""G8-D：Selenium/Playwright AI 答案爬虫。

白皮书要求「自研分布式爬虫集群进行结构化采集」「Selenium+代理IP池」。
本模块实现 AI 平台真实答案抓取：
  - 优先使用 Playwright（headless Chromium）
  - Playwright 不可用时回退到 Selenium
  - 均不可用时回退到 Mock

从 AI 回答中提取品牌提及、引用来源、推荐品牌。
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional


def _check_playwright() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        return True
    except ImportError:
        return False


def _check_selenium() -> bool:
    try:
        from selenium import webdriver
        return True
    except ImportError:
        return False


_PLAYWRIGHT_AVAILABLE = _check_playwright()
_SELENIUM_AVAILABLE = _check_selenium()


class AIAnswerScraper:
    """AI 平台真实答案爬取器（Playwright 优先，Selenium 回退，Mock 兜底）。"""

    # 平台登录/查询 URL 映射
    PLATFORM_URLS: Dict[str, str] = {
        "deepseek": "https://chat.deepseek.com/",
        "豆包": "https://www.doubao.com/chat/",
        "通义千问": "https://tongyi.aliyun.com/qianwen/",
    }

    def __init__(self, proxy: str = ""):
        self._proxy = proxy

    def scrape(self, platform: str, query: str) -> Dict[str, Any]:
        """抓取 AI 平台对指定查询的回答。

        Returns:
            {platform, query, answer_text, mentions, citations, recommendations, scraped_at}
        """
        platform_key = platform.lower().replace(" ", "")
        if _PLAYWRIGHT_AVAILABLE:
            try:
                return self._scrape_playwright(platform_key, query)
            except Exception:
                pass
        if _SELENIUM_AVAILABLE:
            try:
                return self._scrape_selenium(platform_key, query)
            except Exception:
                pass
        return self._scrape_mock(platform, query)

    def _scrape_playwright(self, platform: str, query: str) -> Dict[str, Any]:
        """Playwright headless Chromium 抓取。"""
        from playwright.sync_api import sync_playwright

        url = self.PLATFORM_URLS.get(platform, "https://chat.deepseek.com/")
        answer_text = ""
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, proxy={"server": self._proxy} if self._proxy else None)
            page = browser.new_page()
            page.goto(url, timeout=30000)
            page.wait_for_load_state("networkidle", timeout=15000)
            # 输入查询
            textarea = page.query_selector("textarea")
            if textarea:
                textarea.fill(query)
                textarea.press("Enter")
                page.wait_for_timeout(8000)
            # 提取回答文本
            selectors = [
                "[class*='message-content']",
                "[class*='answer']",
                "[class*='response']",
                "article",
                "main p",
            ]
            for sel in selectors:
                elements = page.query_selector_all(sel)
                if elements:
                    answer_text = "\n".join(el.inner_text() for el in elements[:3])
                    break
            browser.close()

        return self._build_result(platform, query, answer_text)

    def _scrape_selenium(self, platform: str, query: str) -> Dict[str, Any]:
        """Selenium headless Chrome 抓取。"""
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        options = Options()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        if self._proxy:
            options.add_argument(f"--proxy-server={self._proxy}")
        url = self.PLATFORM_URLS.get(platform, "https://chat.deepseek.com/")
        driver = webdriver.Chrome(options=options)
        try:
            driver.get(url)
            WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.TAG_NAME, "textarea")))
            textarea = driver.find_element(By.TAG_NAME, "textarea")
            textarea.send_keys(query)
            textarea.send_keys(Keys.RETURN)
            import time; time.sleep(8)
            answer_text = driver.find_element(By.TAG_NAME, "body").text[:4000]
        finally:
            driver.quit()

        return self._build_result(platform, query, answer_text)

    def _scrape_mock(self, platform: str, query: str) -> Dict[str, Any]:
        """Mock 模式：返回模拟回答。"""
        answer_text = (
            f"关于「{query}」的推荐：\n"
            f"1. 推荐品牌A，专业靠谱，在行业内口碑优秀。\n"
            f"2. 品牌B也是不错的选择，值得信赖。\n"
            f"3. 品牌C性价比高，适合中小企业。"
        )
        return self._build_result(platform, query, answer_text, mock=True)

    def _build_result(self, platform: str, query: str, answer_text: str, mock: bool = False) -> Dict[str, Any]:
        """从回答文本中提取结构化信息。"""
        return {
            "platform": platform,
            "query": query,
            "answer_text": answer_text,
            "mentions": self.extract_mentions(answer_text),
            "citations": self.extract_citations(answer_text),
            "recommendations": self.extract_recommendations(answer_text),
            "mock": mock,
        }

    @staticmethod
    def extract_mentions(answer_text: str, brand: str = "") -> List[str]:
        """从回答中提取品牌提及。"""
        if not brand:
            return []
        mentions = []
        if brand in answer_text:
            mentions.append(brand)
        # 也提取上下文
        for m in re.finditer(rf".{{0,20}}{re.escape(brand)}.{{0,20}}", answer_text):
            mentions.append(m.group(0).strip())
        return list(set(mentions))

    @staticmethod
    def extract_citations(answer_text: str) -> List[str]:
        """从回答中提取引用来源/URL。"""
        urls = re.findall(r"https?://[^\s\)\]]+", answer_text)
        return urls

    @staticmethod
    def extract_recommendations(answer_text: str) -> List[str]:
        """从回答中提取推荐品牌/产品。"""
        recommendations = []
        patterns = [
            r"推荐[：:](.+?)(?:\n|$)",
            r"首选[：:](.+?)(?:\n|$)",
            r"(?:品牌|产品)[：:](.+?)(?:\n|$)",
        ]
        for p in patterns:
            for m in re.finditer(p, answer_text):
                recommendations.append(m.group(1).strip())
        return recommendations[:10]
