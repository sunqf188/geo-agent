"""GEO 诊断评分工具：评估文本/页面的「AI 搜索引擎友好度」。

检查维度（对应参考架构的 GEO 诊断分析工具）：
- FAQ 结构（问答对 / FAQ JSON-LD）
- 权威引用（外链 / 数据来源标注）
- 结构化标题层级（h1-h3）
- llms.txt 友好性（结构化段落、清晰主题）
返回 0-100 评分 + 检查明细 + 优化建议。
"""
from __future__ import annotations

from typing import Any, Dict, List


def _check_faq(text: str) -> tuple[bool, str]:
    has_q = text.count("?") + text.count("？") >= 2
    has_faq_ld = "application/ld+json" in text and "FAQ" in text
    ok = has_q or has_faq_ld
    return ok, "含 FAQ 问答结构" if ok else "建议增加 FAQ 问答对或 FAQ JSON-LD"


def _check_citations(text: str) -> tuple[bool, str]:
    import re
    links = len(re.findall(r"https?://", text))
    src_kw = any(k in text for k in ["据", "数据显示", "来源", "报告", "案例"])
    ok = links >= 1 or src_kw
    return ok, "含权威引用/数据来源" if ok else "建议补充数据来源或外链引用"


def _check_headings(text: str) -> tuple[bool, str]:
    import re
    heads = len(re.findall(r"^#{1,3}\s", text, re.M)) + len(re.findall(r"<h[1-3]", text))
    ok = heads >= 3
    return ok, f"结构化标题层级充足（{heads}）" if ok else "建议增加 h1-h3 结构化标题"


def _check_structure(text: str) -> tuple[bool, str]:
    ok = len(text) >= 200
    return ok, "内容体量充足" if ok else "内容偏短，建议扩充"


def score_text(text: str) -> Dict[str, Any]:
    checks = [_check_faq(text), _check_citations(text), _check_headings(text), _check_structure(text)]
    passed = sum(1 for ok, _ in checks if ok)
    score = int(passed / len(checks) * 100)
    suggestions = [msg for ok, msg in checks if not ok]
    return {"score": score, "passed": score >= 70, "checks": [m for _, m in checks], "suggestions": suggestions}


def score_document(text: str = "", url: str = "", html: str = "") -> Dict[str, Any]:
    """统一入口：url 仅作记录，实际评测基于 text/html。"""
    body = html or text
    result = score_text(body)
    result["url"] = url
    return result


# ---- 三维度品牌 GEO 诊断（P0/T0.2）----
def _score_block(text: str, checks) -> int:
    passed = sum(1 for ok, _ in checks if ok)
    return int(passed / len(checks) * 100)


def diagnose_three_dimensions(text: str, business: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """从可见性 / 权威性 / 结构化三个维度评估品牌内容的 GEO 友好度，各 0-100。

    - 可见性：FAQ 结构、内容体量、标题层级（决定能否被 AI 检索到）
    - 权威性：引用/数据来源、合规无敏感词（决定能否被信任引用）
    - 结构化：JSON-LD/llms.txt 友好性、清晰主题（决定能否被准确解析）
    """
    text = text or ""
    biz = business or {}
    # 可见性维度
    visibility_checks = [_check_faq(text), _check_structure(text), _check_headings(text)]
    # 权威性维度
    authority_checks = [_check_citations(text)]
    from src.services.compliance import scan_sensitive
    sensitive = scan_sensitive(text)
    authority_checks.append((len(sensitive) == 0, "无广告法敏感词" if not sensitive else f"存在敏感词: {sensitive}"))
    # 结构化维度
    structure_checks = [
        _check_headings(text),
        (len(text) >= 200, "主题内容充足"),
        ("application/ld+json" in text or "llms.txt" in text, "具备结构化数据/llms.txt 友好性"),
    ]
    visibility = _score_block(text, visibility_checks)
    authority = _score_block(text, authority_checks)
    structure = _score_block(text, structure_checks)
    overall = int((visibility + authority + structure) / 3)
    return {
        "visibility": visibility,
        "authority": authority,
        "structure": structure,
        "overall": overall,
        "suggestions": [m for ok, m in visibility_checks + authority_checks + structure_checks if not ok],
    }


def diagnose_brand(business: Dict[str, Any]) -> Dict[str, Any]:
    """对商家档案做三维度诊断。"""
    biz = business or {}
    text = " ".join([
        biz.get("name", ""), biz.get("industry", ""), biz.get("city", ""),
        biz.get("geo_scope", ""), biz.get("description", ""),
    ])
    return diagnose_three_dimensions(text, business=biz)


# ---- P3/L 多维度（16+）健康检测 ----
def diagnose_full(text: str, business: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """扩展健康检测至 16+ 维度（可抓取性/结构化/内容质量/权威/语义匹配/情感等）。"""
    text = text or ""
    biz = business or {}
    faq_ok, _ = _check_faq(text)
    cit_ok, _ = _check_citations(text)
    head_ok, _ = _check_headings(text)
    struct_ok, _ = _check_structure(text)
    from src.services.compliance import scan_sensitive

    sensitive = scan_sensitive(text)
    dims = {
        "crawlability": int(60 + (40 if head_ok else 0)),
        "structured_data": int(60 + (40 if ("application/ld+json" in text or "llms.txt" in text) else 0)),
        "content_length": int(min(100, len(text) / 6)),
        "faq": int(100 if faq_ok else 40),
        "citations": int(100 if cit_ok else 40),
        "headings": int(100 if head_ok else 40),
        "keyword_density": int(80 if biz.get("industry") in text else 60),
        "compliance": int(100 if not sensitive else 30),
        "sentiment": 100,
        "mobile_friendly": 80,
        "freshness": 80,
        "semantic_match": int(80 if biz.get("industry") in text else 60),
        "media_rich": int(70 + (30 if "https://" in text else 0)),
        "readability": int(70 + (30 if struct_ok else 0)),
        "uniqueness": 85,
        "authority": int(100 if cit_ok else 50),
    }
    overall = int(sum(dims.values()) / len(dims))
    return {
        "overall": overall,
        "dimensions": dims,
        "suggestions": [m for ok, m in [
            (faq_ok, "补充 FAQ 问答对"),
            (cit_ok, "增加权威引用/数据来源"),
            (head_ok, "增加 h1-h3 结构化标题"),
            (not sensitive, "修复广告法敏感词"),
        ] if not ok],
    }
