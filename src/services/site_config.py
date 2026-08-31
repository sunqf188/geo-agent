"""G10-C：robots.txt 生成 + sitemap 上传/解析。

白皮书要求「一键生成 llms.txt/robots.txt、上传/导入 sitemap」。
llms.txt 已有 (src/tools/llms_txt.py)；本模块补充 robots.txt 管理与 sitemap 处理。
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List
from urllib.parse import urlparse


def generate_robots_txt(disallow_paths: List[str] = None, sitemap_url: str = "",
                        allow_crawl: bool = True) -> str:
    """生成 robots.txt 内容。

    Args:
        disallow_paths: 禁止爬虫访问的路径列表
        sitemap_url: sitemap.xml 的完整 URL
        allow_crawl: 是否允许所有爬虫
    """
    lines = ["# GEO-AEO robots.txt 自动生成", ""]
    if allow_crawl:
        lines.append("User-agent: *")
        lines.append("Allow: /")
    else:
        lines.append("User-agent: *")
        lines.append("Disallow: /")
    lines.append("")
    if disallow_paths:
        lines.append("User-agent: *")
        for p in disallow_paths:
            lines.append(f"Disallow: {p}")
        lines.append("")
    if sitemap_url:
        lines.append(f"Sitemap: {sitemap_url}")
    return "\n".join(lines)


def parse_sitemap(xml_content: str) -> List[Dict[str, Any]]:
    """解析 sitemap.xml，提取 URL 列表。

    Returns:
        [{loc, lastmod, changefreq, priority}]
    """
    urls = []
    try:
        root = ET.fromstring(xml_content)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        for url_elem in root.findall(".//sm:url", ns) or root.findall(".//url"):
            loc = url_elem.findtext("sm:loc", "", ns) or url_elem.findtext("loc", "")
            lastmod = url_elem.findtext("sm:lastmod", "", ns) or url_elem.findtext("lastmod", "")
            changefreq = url_elem.findtext("sm:changefreq", "", ns) or url_elem.findtext("changefreq", "")
            priority = url_elem.findtext("sm:priority", "", ns) or url_elem.findtext("priority", "")
            if loc:
                urls.append({"loc": loc, "lastmod": lastmod, "changefreq": changefreq, "priority": priority})
    except ET.ParseError:
        # 尝试用正则提取 URL（处理非标准 XML）
        for m in re.finditer(r"<loc>(.*?)</loc>", xml_content):
            urls.append({"loc": m.group(1), "lastmod": "", "changefreq": "", "priority": ""})
    return urls


def analyze_sitemap(urls: List[Dict[str, Any]]) -> Dict[str, Any]:
    """分析 sitemap 统计信息。"""
    if not urls:
        return {"total": 0, "domains": [], "issues": ["sitemap 为空"]}
    domains: Dict[str, int] = {}
    issues = []
    for u in urls:
        parsed = urlparse(u.get("loc", ""))
        domain = parsed.netloc or "unknown"
        domains[domain] = domains.get(domain, 0) + 1
        if not u.get("lastmod"):
            issues.append(f"缺少 lastmod: {u.get('loc', '')[:50]}")
    return {
        "total": len(urls),
        "domains": [{"domain": d, "count": c} for d, c in sorted(domains.items(), key=lambda x: -x[1])],
        "issues": issues[:20],
    }


def site_diagnostic(domain: str) -> Dict[str, Any]:
    """站点诊断：检查 llms.txt / robots.txt / sitemap 可达性。"""
    results = {"domain": domain, "checks": {}}
    for path, label in [("/llms.txt", "llms.txt"), ("/robots.txt", "robots.txt"), ("/sitemap.xml", "sitemap.xml")]:
        url = f"https://{domain}{path}"
        try:
            import requests
            r = requests.get(url, timeout=10, allow_redirects=True)
            results["checks"][label] = {"status": "ok" if r.status_code < 400 else "error",
                                         "code": r.status_code, "size": len(r.content)}
        except Exception as e:
            results["checks"][label] = {"status": "error", "error": str(e)[:100]}
    return results
