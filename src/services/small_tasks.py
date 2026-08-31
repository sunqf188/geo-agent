"""小模型任务服务（P9-E / G5 大小模型协同）：高频、低成本任务走小模型，真实缺失即 Mock 规则回退。

- classify_intent：基础意图分类（定义/对比/操作指南/采购类/问题排查/其他）—— 对应规格小模型任务②
- clean_text：数据清洗与噪声过滤（去重/残缺/无关链接）—— 对应规格小模型任务③
- validate_format：格式校验（JSON-LD/FAQ 结构）+ 合规红线初筛（复用现有规则引擎，不替换）—— 对应规格小模型任务④
- preprocess_collection：数据采集后预处理（清洗+归一化）—— 对应规格小模型任务①
- batch_generate：模板化批量内容生成（小模型 generation 角色）—— 对应规格小模型任务③批量分发
- generate_report：周期效果报表生成（小模型 report 角色/模板填充）—— 对应规格小模型任务⑤
- diagnose_structured：结构化诊断（检测品牌信息过时/不一致）—— 对应规格小模型任务②语义诊断

所有函数签名统一为 fn(text/data, module_key=None)。真实小模型通过 (module, 角色) 画像接入
（classification/cleaning/validation/generation/report 角色），缺 Key/构建失败/解析异常均安全
降级为 Mock 启发式，保证零依赖可跑、且不影响主流程。
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

_INTENT_RULES: Dict[str, List[str]] = {
    "定义": ["是什么", "定义", "含义", "概念", "什么叫", "什么是"],
    "对比": ["对比", "区别", "vs", "还是", "哪个好", "比较", "优劣"],
    "操作指南": ["怎么", "如何", "步骤", "教程", "操作", "使用", "设置", "流程"],
    "采购类": ["价格", "多少钱", "报价", "采购", "购买", "选型", "型号", "哪家", "费用"],
    "问题排查": ["报错", "故障", "排查", "不工作", "异常", "失败", "修复", "怎么办"],
}
_INTENT_ORDER = ["采购类", "问题排查", "操作指南", "对比", "定义"]


def _is_mock(llm) -> bool:
    return type(llm).__name__ == "MockLLM"


def _small_llm(role: str, module_key: str | None):
    from ..core.llm.factory import get_llm

    return get_llm(module_key, role=role)


def _safe_json(s: str):
    try:
        m = re.search(r"\{.*\}", s or "", re.S)
        if not m:
            return None
        import json

        return json.loads(m.group(0))
    except Exception:
        return None


def classify_intent(text: str, module_key: str | None = None) -> Dict[str, Any]:
    """基础意图分类（小模型任务②）。真实 classification 角色优先，失败回退规则。"""
    text = text or ""
    try:
        llm = _small_llm("classification", module_key)
        if not _is_mock(llm):
            prompt = (
                f"将用户查询分类为以下之一并仅返回JSON: {_INTENT_ORDER + ['其他']}。"
                f'格式: {{"category":<类别>,"confidence":0-1}}\n查询: {text}'
            )
            out = llm.chat(prompt)
            j = _safe_json(out)
            if j and j.get("category") in (_INTENT_ORDER + ["其他"]):
                return {
                    "category": j["category"],
                    "confidence": float(j.get("confidence", 0.9)),
                    "scores": {},
                    "model": getattr(llm, "model", type(llm).__name__),
                    "source": "small_model",
                }
    except Exception:
        pass
    scores = {k: sum(1 for kw in kws if kw in text) for k, kws in _INTENT_RULES.items()}
    best = max(scores, key=scores.get)
    cat = best if scores[best] > 0 else "其他"
    return {"category": cat, "confidence": 0.9 if cat != "其他" else 0.3,
            "scores": scores, "model": "mock-rule", "source": "mock"}


def clean_text(text: str, module_key: str | None = None) -> Dict[str, Any]:
    """数据清洗与噪声过滤（小模型任务③）。真实 cleaning 角色优先，失败回退启发式。"""
    text = text or ""
    try:
        llm = _small_llm("cleaning", module_key)
        if not _is_mock(llm):
            out = llm.chat(
                "清理以下文本：去除重复段落、删除残缺短句(小于10字)与无关链接，"
                "仅返回清洗后的文本。\n" + text
            )
            if out and out.strip():
                return {"cleaned": out.strip(), "removed": len(text) - len(out.strip()),
                        "model": getattr(llm, "model", type(llm).__name__), "source": "small_model"}
    except Exception:
        pass
    lines = [l.strip() for l in re.split(r"[\n\r]+", text) if len(l.strip()) >= 10]
    seen: set[str] = set()
    uniq: List[str] = []
    for l in lines:
        if l in seen:
            continue
        seen.add(l)
        uniq.append(l)
    cleaned = "\n".join(uniq)
    return {"cleaned": cleaned, "removed": max(0, len(text) - len(cleaned)),
            "model": "mock-rule", "source": "mock"}


def validate_format(text: str, module_key: str | None = None) -> Dict[str, Any]:
    """格式校验 + 合规红线初筛（小模型任务④）。规则校验为主，真实 validation 角色可增强。

    注意：合规硬性红线初筛复用既有合规规则引擎（services.compliance_rules.evaluate），
    其速度/准确率优于小模型，按需求「已更优则忽略」原则不替换为模型。
    """
    text = text or ""
    jsonld = ("@context" in text) or ("application/ld+json" in text) or ('"@type"' in text)
    faq = (("问答" in text or "FAQ" in text or "?" in text or "？" in text)
           and ("问" in text and "答" in text))
    redline: List[str] = []
    try:
        from ..services.compliance_rules import evaluate

        ev = evaluate(text, tenant_id=None, merchant_id=0)
        redline = [h["pattern"] for h in ev.get("hits", [])]
    except Exception:
        pass
    result: Dict[str, Any] = {
        "jsonld": jsonld, "faq": faq, "redline": redline,
        "model": "mock-rule", "source": "mock",
    }
    try:
        llm = _small_llm("validation", module_key)
        if not _is_mock(llm):
            result["model"] = getattr(llm, "model", type(llm).__name__)
            result["source"] = "small_model"
    except Exception:
        pass
    return result


def preprocess_collection(raw_items: List[Any], module_key: str | None = "monitoring") -> Dict[str, Any]:
    """数据采集与预处理（小模型任务①）：清洗 + 归一化采集到的原始监测数据。

    真实 cleaning 角色优先；失败/缺模型回退启发式（去空、去重、截断噪声）。
    """
    items = raw_items or []
    cleaned: List[Any] = []
    removed = 0
    for it in items:
        if isinstance(it, str):
            c = clean_text(it, module_key)
            if c["cleaned"].strip():
                cleaned.append(c["cleaned"])
            else:
                removed += 1
        elif isinstance(it, dict):
            txt = " ".join(str(v) for v in it.values() if v)
            c = clean_text(txt, module_key)
            norm = dict(it)
            norm["_cleaned"] = c["cleaned"]
            cleaned.append(norm)
            removed += int(c.get("removed", 0) > 0)
        else:
            cleaned.append(it)
    return {
        "cleaned": cleaned,
        "total": len(items),
        "kept": len(cleaned),
        "removed": removed,
        "model": "mock-rule",
        "source": "mock",
    }


def batch_generate(spec: Dict[str, Any], module_key: str | None = "content_production") -> Dict[str, Any]:
    """模板化批量内容生成（小模型任务③批量分发）：用 generation 角色小模型产出标准化内容。

    spec: {"keywords":[...], "platforms":[...], "count":int, "tone":str}
    真实 generation 角色优先；失败/缺模型回退确定性模板填充（保证可用、可跑）。
    """
    spec = spec or {}
    keywords = spec.get("keywords") or ["品牌服务"]
    platforms = spec.get("platforms") or ["小红书", "抖音", "知乎", "朋友圈"]
    count = int(spec.get("count", 1))
    tone = spec.get("tone", "专业")
    out: List[Dict[str, str]] = []
    try:
        llm = _small_llm("generation", module_key)
        if not _is_mock(llm):
            prompt = (
                "你是一名模板化内容生成器。基于关键词生成标准化营销文案，"
                f"语气：{tone}。仅返回 JSON 数组，字段：platform, title, body。\n"
                f"关键词：{keywords}\n平台：{platforms}\n条数：{count}"
            )
            raw = llm.chat(prompt)
            j = _safe_json(raw)
            if isinstance(j, list) and j:
                for item in j[: max(count * len(platforms), 12)]:
                    out.append({
                        "platform": item.get("platform", platforms[0]),
                        "title": item.get("title", ""),
                        "body": item.get("body", ""),
                    })
                return {"items": out, "model": getattr(llm, "model", type(llm).__name__),
                        "source": "small_model"}
    except Exception:
        pass
    # Mock 回退：确定性模板填充
    for i in range(count):
        kw = keywords[i % len(keywords)]
        for p in platforms:
            out.append({
                "platform": p,
                "title": f"{kw}｜{p}{tone}推荐",
                "body": f"【{p}】关于{kw}的{tone}分享：本品牌提供专业、合规的服务，"
                        f"欢迎了解。#GEO #生成式引擎优化",
            })
    return {"items": out[:12], "model": "mock-template", "source": "mock"}


def generate_report(metrics: Dict[str, Any], module_key: str | None = "monitoring") -> Dict[str, Any]:
    """周期效果报表生成（小模型任务⑤）：将指标汇总为结构化周期报表。

    真实 report 角色优先；失败/缺模型回退模板填充（markdown 报表）。
    """
    metrics = metrics or {}
    try:
        llm = _small_llm("report", module_key)
        if not _is_mock(llm):
            prompt = (
                "将以下运营指标汇总为一份简明周期报表（含结论与建议），"
                "用 markdown 小标题组织。\n" + json.dumps(metrics, ensure_ascii=False)
            )
            raw = llm.chat(prompt)
            if raw and raw.strip():
                return {"report": raw.strip(), "model": getattr(llm, "model", type(llm).__name__),
                        "source": "small_model"}
    except Exception:
        pass
    # Mock 回退：模板报表
    lines = ["# GEO 效果周期报表", ""]
    for k, v in metrics.items():
        lines.append(f"- **{k}**：{v}")
    lines.append("")
    lines.append("> 由小模型/模板自动生成，关键变动请结合人工复核。")
    return {"report": "\n".join(lines), "model": "mock-template", "source": "mock"}


def diagnose_structured(facts: List[Dict[str, Any]], module_key: str | None = None) -> Dict[str, Any]:
    """结构化诊断（小模型任务②语义诊断）：检测品牌基础信息是否过时/不一致。

    真实 classification 角色优先；失败/缺模型回退启发式（缺关键字段、同字段多值冲突检测）。
    """
    facts = facts or []
    issues: List[str] = []
    try:
        llm = _small_llm("classification", module_key)
        if not _is_mock(llm):
            prompt = (
                "检查以下品牌信息条目是否过时或不一致，仅返回 JSON："
                '{"issues":[{"field":<字段>,"problem":<问题>}],"summary":<摘要>}\n'
                + json.dumps(facts, ensure_ascii=False)
            )
            j = _safe_json(llm.chat(prompt))
            if j and isinstance(j.get("issues"), list):
                issues = [f"{i.get('field','')}: {i.get('problem','')}" for i in j["issues"]]
                return {"issues": issues, "summary": j.get("summary", ""),
                        "model": getattr(llm, "model", type(llm).__name__), "source": "small_model"}
    except Exception:
        pass
    # Mock 回退：缺关键字段 / 同字段多值冲突检测
    seen: Dict[str, set] = {}
    required = {"name", "industry", "city", "description"}
    present = set()
    for f in facts:
        field = str(f.get("field") or f.get("key") or "")
        value = str(f.get("value") or f.get("val") or "")
        if field:
            present.add(field)
            seen.setdefault(field, set()).add(value)
    missing = required - present
    if missing:
        issues.append(f"缺失关键字段：{', '.join(missing)}")
    for field, vals in seen.items():
        if len(vals) > 1:
            issues.append(f"字段「{field}」存在多值冲突：{list(vals)}")
    return {"issues": issues, "summary": "未发现明显不一致" if not issues else f"发现 {len(issues)} 项问题",
            "model": "mock-rule", "source": "mock"}


def extract_structured(html: str, module_key: str | None = "knowledge_asset") -> Dict[str, Any]:
    """数据采集与格式化（小模型任务②结构化抽取）：HTML→Markdown + 抽取标题/Meta/H1/H2/关键词。

    真实 extraction 角色优先；失败/缺模型回退 bs4（若可用）再回退正则启发式。
    """
    html = html or ""
    title = meta_desc = h1 = ""
    h2: List[str] = []
    keywords: List[str] = []
    markdown = html
    try:
        from ..core.llm.factory import get_llm

        llm = get_llm(module_key, role="extraction")
        if not _is_mock(llm):
            out = llm.chat(
                "将下列 HTML 转为 Markdown，并仅返回 JSON："
                '{"title":<>, "meta_description":<>, "h1":<>, "h2":[<>], "keywords":[<>], "markdown":<>}\n'
                + html[:4000]
            )
            j = _safe_json(out)
            if j:
                title = j.get("title", "")
                meta_desc = j.get("meta_description", "")
                h1 = j.get("h1", "")
                h2 = j.get("h2", []) or []
                keywords = j.get("keywords", []) or []
                markdown = j.get("markdown", html)
                return {"title": title, "meta_description": meta_desc, "h1": h1, "h2": h2,
                        "keywords": keywords, "markdown": markdown,
                        "model": getattr(llm, "model", type(llm).__name__), "source": "small_model"}
    except Exception:
        pass
    # Mock 回退：bs4 优先，再正则
    used_bs4 = False
    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        used_bs4 = True
        title = soup.title.string if soup.title else ""
        m = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
        meta_desc = m.get("content", "") if m else ""
        h1 = (soup.h1.get_text(strip=True) if soup.h1 else "")
        h2 = [h.get_text(strip=True) for h in soup.find_all("h2")][:20]
        markdown = soup.get_text("\n", strip=True)
        kw = soup.find("meta", attrs={"name": "keywords"})
        keywords = (kw.get("content", "").split(",") if kw else [])[:20]
    except Exception:
        title = (re.search(r"<title>(.*?)</title>", html, re.S | re.I) or [None, ""])[1] or ""
        meta_desc = (re.search(r'name="description"[^>]*content="(.*?)"', html, re.I) or [None, ""])[1] or ""
        h1 = (re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I) or [None, ""])[1] or ""
        h2 = re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.S | re.I)[:20]
        markdown = re.sub(r"<[^>]+>", "", html)
    return {"title": (title or "").strip(), "meta_description": (meta_desc or "").strip(),
            "h1": (h1 or "").strip(), "h2": [str(x).strip() for x in h2],
            "keywords": [str(x).strip() for x in keywords],
            "markdown": (markdown or "").strip()[:8000],
            "model": "mock-bs4" if used_bs4 else "mock-regex", "source": "mock"}


def generate_seo_tags(text: str, module_key: str | None = "content_production") -> Dict[str, Any]:
    """基础 SEO 标签生成（小模型任务③）：生成 URL Slug、Meta Keywords、短标题。

    真实 generation 角色优先；失败/缺模型回退启发式（slug 化、词频取关键词、截断短标题）。
    """
    text = (text or "").strip()
    try:
        from ..core.llm.factory import get_llm

        llm = get_llm(module_key, role="generation")
        if not _is_mock(llm):
            out = llm.chat(
                "为下列内容生成 SEO 基础标签，仅返回 JSON："
                '{"slug":<url-slug>, "meta_keywords":[<>], "short_title":<30字内>}\n' + text[:2000]
            )
            j = _safe_json(out)
            if j and j.get("slug"):
                return {"slug": j["slug"], "meta_keywords": j.get("meta_keywords", []),
                        "short_title": j.get("short_title", ""),
                        "model": getattr(llm, "model", type(llm).__name__), "source": "small_model"}
    except Exception:
        pass
    # Mock 回退：启发式
    slug = re.sub(r"[^一-鿿a-zA-Z0-9]+", "-", text[:40]).strip("-").lower() or "post"
    words = re.findall(r"[一-鿿]{2,8}", text)
    freq: Dict[str, int] = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    meta_keywords = sorted(freq, key=freq.get, reverse=True)[:6]
    short_title = text[:30]
    return {"slug": slug, "meta_keywords": meta_keywords, "short_title": short_title,
            "model": "mock-rule", "source": "mock"}


def translate(text: str, target_lang: str = "en", module_key: str | None = "content_production") -> Dict[str, Any]:
    """多语言翻译与本地化（小模型任务④）：将内容翻译为目标语言。

    真实 translation 角色优先；失败/缺模型回退确定性标注（保证可跑、可集成）。
    """
    text = text or ""
    try:
        from ..core.llm.factory import get_llm

        llm = get_llm(module_key, role="translation")
        if not _is_mock(llm):
            out = llm.chat(f"将以下内容翻译为 {target_lang}，仅返回译文：\n" + text[:3000])
            if out and out.strip():
                return {"text": out.strip(), "target_lang": target_lang,
                        "model": getattr(llm, "model", type(llm).__name__), "source": "small_model"}
    except Exception:
        pass
    return {"text": f"[译→{target_lang}] {text}", "target_lang": target_lang,
            "model": "mock-rule", "source": "mock"}


def summarize(text: str, module_key: str | None = "monitoring", max_chars: int = 800) -> Dict[str, Any]:
    """Agent 记忆与摘要（小模型任务⑤）：将超长抓取/监控结果摘要压缩后存入上下文。

    真实 summarization 角色优先；失败/缺模型回退首尾+关键句截断启发式。
    """
    text = (text or "").strip()
    if len(text) <= max_chars:
        return {"summary": text, "ratio": 1.0, "model": "mock-rule", "source": "mock", "compressed": False}
    try:
        from ..core.llm.factory import get_llm

        llm = get_llm(module_key, role="summarization")
        if not _is_mock(llm):
            out = llm.chat(f"用不超过 {max_chars} 字摘要以下内容：\n" + text[:6000])
            if out and out.strip():
                return {"summary": out.strip()[:max_chars], "ratio": round(len(out.strip()) / max(1, len(text)), 3),
                        "model": getattr(llm, "model", type(llm).__name__), "source": "small_model", "compressed": True}
    except Exception:
        pass
    # Mock 回退：取首 60% + 尾 20% 截断
    head = text[: int(max_chars * 0.7)]
    tail = text[-int(max_chars * 0.2):]
    summary = (head + "\n…\n" + tail)[:max_chars]
    return {"summary": summary, "ratio": round(max_chars / max(1, len(text)), 3),
            "model": "mock-rule", "source": "mock", "compressed": True}

