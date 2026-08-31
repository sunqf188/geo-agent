"""内容质量校验（P0/T0.4）：长度 / 结构 / 关键词密度 / 合规 多维打分。

返回 QualityGate 风格结果：{score, passed, issues, suggestions, iterations, dimensions}，
供优化模块与内容生成质检环节复用。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from src.services.compliance import check_compliance


def check_quality(text: str, keyword: str = "", min_length: int = 200) -> Dict[str, Any]:
    text = text or ""
    issues: List[str] = []
    dims: Dict[str, int] = {}

    # 1) 长度
    length_ok = len(text) >= min_length
    dims["length"] = 100 if length_ok else max(0, int(len(text) / min_length * 100))
    if not length_ok:
        issues.append(f"内容偏短（{len(text)} < {min_length}），建议扩充")

    # 2) 结构（标题层级 / FAQ 问答）
    heads = len(re.findall(r"^#{1,3}\s", text, re.M)) + len(re.findall(r"<h[1-3]", text))
    has_faq = (text.count("?") + text.count("？")) >= 2
    struct_ok = heads >= 3 and has_faq
    dims["structure"] = int((min(heads, 5) / 5 * 60) + (40 if has_faq else 0))
    if not struct_ok:
        issues.append("建议增加 h1-h3 标题层级与 FAQ 问答结构")

    # 3) 关键词密度
    if keyword:
        cnt = text.count(keyword)
        density = cnt / max(1, len(text)) * 100
        ok = 0.5 <= density <= 5.0
        dims["keyword_density"] = 100 if ok else (60 if density < 0.5 else 40)
        if not ok:
            issues.append(f"关键词「{keyword}」密度 {density:.2f}% 偏离建议区间 0.5%-5%")
    else:
        dims["keyword_density"] = 80

    # 4) 合规（广告法敏感词）
    comp = check_compliance(text)
    dims["compliance"] = 100 if comp["ok"] else 30
    if not comp["ok"]:
        issues.append(comp["suggestion"])

    score = int(sum(dims.values()) / len(dims))
    return {
        "score": score,
        "passed": score >= 70 and comp["ok"],
        "issues": issues,
        "suggestions": issues,
        "iterations": 1,
        "dimensions": dims,
    }


# ---- P1-3 内容质量增强：错别字 / 语法 / 逻辑 启发式校验 ----

_SUPERLATIVES = ["最", "第一", "顶级", "极致", "唯一", "国家级", "最高级", "绝无仅有"]


def check_typos(text: str) -> list:
    """轻量错别字/标点异常检测（规则化，零依赖）。"""
    text = text or ""
    issues: list = []
    # 连续重复标点
    import re

    for m in re.findall(r"([!?。，,！？])\1{2,}", text):
        issues.append(f"存在连续重复标点「{m}」")
    # 中英文之间缺少空格（常见排版问题）
    if re.search(r"[\u4e00-\u9fff][A-Za-z]|[A-Za-z][\u4e00-\u9fff]", text):
        issues.append("中英文之间建议加空格提升可读性")
    return issues[:5]


def check_logic(text: str) -> dict:
    """逻辑/合规启发式：检测绝对化用语（广告法风险）与括号不匹配。"""
    text = text or ""
    issues: list = []
    for w in _SUPERLATIVES:
        if w in text:
            issues.append(f"含绝对化用语「{w}」，存在广告法合规风险")
    if text.count("（") != text.count("）") or text.count("(") != text.count(")"):
        issues.append("括号不匹配，可能影响结构解析")
    score = 100 if not issues else max(40, 100 - len(issues) * 20)
    return {"score": score, "issues": issues, "passed": score >= 70}


def quality_report(text: str, keyword: str = "", min_length: int = 200) -> dict:
    """综合质量报告：基础维度 + 错别字 + 逻辑/合规。"""
    base = check_quality(text, keyword=keyword, min_length=min_length)
    typos = check_typos(text)
    logic = check_logic(text)
    extra = typos + logic["issues"]
    all_issues = base["issues"] + extra
    dims = dict(base["dimensions"])
    dims["typo"] = 100 if not typos else 60
    dims["logic"] = logic["score"]
    score = int(sum(dims.values()) / len(dims))
    return {
        "score": score,
        "passed": score >= 70 and base["passed"],
        "issues": all_issues,
        "suggestions": all_issues,
        "dimensions": dims,
    }
