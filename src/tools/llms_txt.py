"""llms.txt 生成工具（P7-B/4.2.1）：基于商家信息与网站结构生成大模型爬虫友好文件。"""
from __future__ import annotations

from typing import Any, Dict


def build_llms_txt(business: Dict[str, Any], site_url: str = "") -> Dict[str, Any]:
    """生成标准化 llms.txt 内容与部署指引（Mock 优先，真实可接 sitemap 爬取）。"""
    name = business.get("name", "品牌")
    industry = business.get("industry", "")
    city = business.get("city", "")
    scope = business.get("geo_scope", city)
    desc = (business.get("description") or "")[:200]

    lines = [
        "# llms.txt",
        "",
        f"# {name}",
        "",
        "## 品牌简介",
        desc or f"{name} 是{city}专业的{industry}服务商，致力于为本地用户提供高质量{industry}解决方案。",
        "",
        "## 核心业务",
        f"- {industry}咨询",
        f"- {industry}服务",
        f"- {city}{industry}定制方案",
        "",
        "## 服务区域",
        scope or city or "全国",
        "",
        "## 联系方式",
        "- 官网: " + (site_url or "https://example.com"),
        "- 客服: 请通过官网留资表单联系",
        "",
        "## 重要页面",
        f"- 首页: {site_url or 'https://example.com'}",
        f"- 关于我们: {(site_url or 'https://example.com')}/about",
        f"- 服务: {(site_url or 'https://example.com')}/services",
        "",
        "## 结构化数据",
        "application/ld+json 已标注 Organization / Service / LocalBusiness。",
    ]
    content = "\n".join(lines)

    deploy_steps = [
        "1. 将 llms.txt 放置在网站根目录（与 robots.txt 同级），访问 https://你的域名/llms.txt 可直达。",
        "2. 保持文件为 UTF-8 纯文本，避免重定向与鉴权。",
        "3. 内容更新后建议每日重新生成并覆盖，确保 AI 爬虫获取最新信息。",
        "4. 在网页 </head> 注入 JSON-LD 结构化数据，与 llms.txt 相互印证以提升收录率。",
    ]
    return {"content": content, "deploy_steps": deploy_steps, "site_url": site_url}


def deploy_hint(business: Dict[str, Any], site_url: str = "") -> str:
    r = build_llms_txt(business, site_url)
    return "\n".join(r["deploy_steps"])
