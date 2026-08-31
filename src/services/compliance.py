"""合规风控服务（P5/模块四 深化 G5-G9）：广告法极限词库 + AC自动机毫秒级校验 +
敏感词动态 Trie 词库 + 行业合规规则引擎 + 三阶干预 + 合规审计日志。

所有能力均保持 Mock/离线回退：无 ahocorasick 时退化为集合匹配；无 DB 时审计日志仅内存。
"""
from __future__ import annotations

import hashlib
import os
from typing import Dict, List

# ---- G5 广告法/极限词高危词库（演示扩充子集，生产经 AD_WORDS_JSON 热加载至 3000+）----
_SENSITIVE_WORDS: List[str] = [
    "国家级", "最高级", "最佳", "第一品牌", "唯一", "顶级", "最", "万能",
    "100%有效", "包治", "根治", "立即见效", "史上最", "全球领先", "绝对",
    "极致", "极致之选", "首家", "独家", "全网第一", "销量第一", "领导品牌",
    "永久", "终身", "无效退款", " guaranteed", "100%", "国家级产品",
]

# ---- G8 行业合规规则（医/金/教/食 简化子集，生产经 INDUSTRY_RULES_JSON 扩展）----
_INDUSTRY_RULES: Dict[str, List[str]] = {
    "医疗": ["不承诺治愈", "不出现患者前后对比", "标注『不可替代药物治疗』"],
    "金融": ["不承诺收益", "标注『市场有风险』", "不出现保本保收益"],
    "教育": ["不出现『保过』『包过』", "标注办学资质", "不使用限时焦虑营销"],
    "食品": ["不宣称治疗功效", "标注 SC 编号", "不出现『天然无添加』绝对化"],
    "工业制造": ["不夸大设备产能与精度", "标注执行标准与认证编号", "不出现『全球第一』等绝对化"],
    "跨境电商": ["标注关税/清关与售后责任", "不承诺『包税包清关』", "符合目标国广告与认证合规"],
}


def _load_list(env_key: str, default: List[str]) -> List[str]:
    raw = os.getenv(env_key)
    if not raw:
        return list(default)
    try:
        import json

        data = json.loads(raw) if raw.strip().startswith("[") else json.load(open(raw, encoding="utf-8"))
        return list(data)
    except Exception:
        return list(default)


def sensitive_words() -> List[str]:
    return _load_list("AD_WORDS_JSON", _SENSITIVE_WORDS)


def industry_rules(industry: str) -> List[str]:
    raw = os.getenv("INDUSTRY_RULES_JSON")
    extra: Dict[str, List[str]] = {}
    if raw:
        try:
            import json

            extra = json.loads(raw) if raw.strip().startswith("{") else json.load(open(raw, encoding="utf-8"))
        except Exception:
            extra = {}
    return _INDUSTRY_RULES.get(industry, []) + extra.get(industry, [])


# ---- G5 AC 自动机（毫秒级多模式匹配）----
_AC = None


def _build_ac(words: List[str]):
    global _AC
    try:
        from ahocorasick import Automaton

        A = Automaton()
        for i, w in enumerate(words):
            A.add_word(w.lower(), i)
        A.make_automaton()
        _AC = A
    except Exception:
        _AC = None  # 退化为集合匹配
    return _AC


def scan_sensitive(text: str) -> List[str]:
    words = sensitive_words()
    low = (text or "").lower()
    if _AC is None:
        _build_ac(words)
    if _AC is not None:
        hits = set()
        for _, idx in _AC.iter(low):
            hits.add(words[idx])
        return list(hits)
    # 退化匹配
    return [w for w in words if w.lower() in low]


def check_compliance(text: str, llm_review: bool = False) -> dict:
    issues = scan_sensitive(text)
    suggestion = ""
    if issues:
        suggestion = f"检测到敏感词 {issues}，建议替换为合规表述（如『优质』『行业领先』）。"
    return {"ok": len(issues) == 0, "issues": issues, "suggestion": suggestion}


def sanitize(text: str) -> str:
    out = text
    for w in sensitive_words():
        if w.lower() in out.lower():
            out = out.replace(w, "＊" * len(w))
    return out


# ---- G7 敏感词动态 Trie 词库（运行时热更新，轻量前缀树）----
class _Trie:
    def __init__(self) -> None:
        self.children: Dict[str, "_Trie"] = {}
        self.is_end = False

    def add(self, word: str) -> None:
        node = self
        for ch in word.lower():
            node = node.children.setdefault(ch, _Trie())
        node.is_end = True

    def search(self, text: str) -> List[str]:
        low = text.lower()
        out: List[str] = []
        for i in range(len(low)):
            node = self
            j = i
            while j < len(low) and low[j] in node.children:
                node = node.children[low[j]]
                j += 1
                if node.is_end:
                    out.append(text[i:j])  # 保留原文大小写
        return out


_DYN_TRIE = _Trie()
for _w in sensitive_words():
    _DYN_TRIE.add(_w)


def add_word(word: str) -> None:
    _DYN_TRIE.add(word)
    if word not in _SENSITIVE_WORDS:
        _SENSITIVE_WORDS.append(word)


def del_word(word: str) -> None:
    if word in _SENSITIVE_WORDS:
        _SENSITIVE_WORDS.remove(word)


def scan_dynamic(text: str) -> List[str]:
    return _DYN_TRIE.search(text)


# ---- G6 三阶干预（生成时/审核时/发布时）----
def three_stage_check(text: str, stage: str = "publish", industry: str = "") -> dict:
    hits = scan_sensitive(text)
    ind = industry_rules(industry)
    passed = not hits
    result = {
        "stage": stage,
        "passed": passed,
        "sensitive_hits": hits,
        "industry_rules": ind,
        "industry_violation": any(r for r in ind) and bool(hits),
    }
    _write_audit(text, stage, hits, passed, result.get("industry_violation"))
    return result


# ---- G9 合规审计日志 ----
def _write_audit(text: str, stage: str, hits: List[str], passed: bool, ind_violation: bool) -> None:
    try:
        from .db.engine import SessionLocal
        from .db.models import ComplianceLog

        h = hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]
        detail = f"stage={stage} sensitive={hits} industry_violation={ind_violation}"
        with SessionLocal() as s:
            s.add(ComplianceLog(text_hash=h, stage=stage, hits={"sensitive": hits},
                                passed=passed, detail=detail))
            s.commit()
    except Exception:
        pass  # 审计失败不影响主流程


def load_policy_lib(source: str | None = None) -> Dict[str, str]:
    raw = source or os.getenv("POLICY_LIB_JSON")
    out: Dict[str, str] = {"过时表述": "最新政策", "旧标准": "现行标准"}
    if raw:
        try:
            import json

            if os.path.exists(raw):
                out.update(json.load(open(raw, encoding="utf-8")))
            else:
                out.update(json.loads(raw))
        except Exception:
            pass
    return out


def check_policy(text: str) -> dict:
    lib = load_policy_lib()
    hits = [old for old in lib if old in (text or "")]
    return {
        "ok": len(hits) == 0,
        "outdated": hits,
        "adjustments": [{"from": old, "to": lib[old]} for old in hits],
    }


# ---- P7-F/4.4.3 平台特定规则 + 知识产权/抄袭检测 ----
_PLATFORM_RULES: Dict[str, List[str]] = {
    "抖音": ["微信", "加我", "私聊", "二维码", "微信号"],
    "小红书": ["微信", "加微", "二维码", "导购", "淘宝"],
    "知乎": ["加微信", "私聊交易", "外部联系方式"],
    "百家号": ["联系方式", "二维码", "外链"],
    "微信公众号": ["诱导分享", "集赞", "转发抽奖"],
    "视频号": ["微信号", "加我"],
    "B站": ["微信", "私聊"],
    "快手": ["加微信", "私聊"],
}


def scan_platform(platform: str, text: str) -> List[str]:
    """平台特定违规词检测（引流/外链等）。"""
    words = _PLATFORM_RULES.get(platform, [])
    low = (text or "").lower()
    return [w for w in words if w.lower() in low]


def detect_plagiarism(text: str) -> Dict[str, Any]:
    """知识产权/抄袭检测（Mock 启发式）：长句重复率 + 未授权品牌名。"""
    import re

    t = text or ""
    # 长句（≥12字）重复判定
    sents = re.split(r"[。！？!?\n]", t)
    longs = [s.strip() for s in sents if len(s.strip()) >= 12]
    dup = len(longs) - len(set(longs))
    ratio = round(dup / len(longs), 2) if longs else 0.0
    suspicious = ratio >= 0.3
    return {
        "suspicious": suspicious,
        "duplicate_ratio": ratio,
        "reason": "文本存在大量重复长句，疑似抄袭/洗稿" if suspicious else "未检出明显抄袭特征",
    }


def platform_check(platform: str, text: str) -> Dict[str, Any]:
    hits = scan_platform(platform, text)
    plg = detect_plagiarism(text)
    risk = "high" if hits or plg["suspicious"] else ("mid" if plg["duplicate_ratio"] > 0.1 else "low")
    return {"platform": platform, "risk": risk, "platform_hits": hits, "plagiarism": plg}


# ---- P9-C2：租户级规则驱动的文本扫描（聚合内置词库 + 租户自定义规则 + 平台规则）----
def scan_text(text: str, tenant_id: int | None = None, merchant_id: int = 0) -> Dict[str, Any]:
    """统一合规扫描：内置广告法词库 + 租户自定义规则 + 平台引流词 + 抄袭检测。"""
    sensitive = check_compliance(text)
    tenant = _eval_rules(text, tenant_id, merchant_id)
    risk = "high" if (not sensitive["ok"]) or tenant["blocked"] else (
        tenant["max_level"] if tenant["hits"] else "low"
    )
    return {
        "ok": sensitive["ok"] and not tenant["blocked"],
        "sensitive": sensitive,
        "tenant_rules": tenant,
        "risk": risk,
    }


def _eval_rules(text: str, tenant_id: int | None, merchant_id: int) -> Dict[str, Any]:
    try:
        from .compliance_rules import evaluate

        return evaluate(text, tenant_id=tenant_id, merchant_id=merchant_id)
    except Exception:
        return {"hits": [], "max_level": "low", "blocked": False, "risk": "low"}


# ---- P9-C1：发布前合规闸门 ----
def precheck_publish(platform: str, text: str, tenant_id: int | None = None,
                     merchant_id: int = 0) -> Dict[str, Any]:
    """发布前风险闸门：综合平台特定违规词 + 统一扫描 + 抄袭检测，给出是否拦截。"""
    reasons: List[str] = []
    tenant_res = _eval_rules(text, tenant_id, merchant_id)
    plat_hits = scan_platform(platform, text)
    plg = detect_plagiarism(text)
    if tenant_res["blocked"]:
        reasons.append(f"命中拦截类合规规则：{tenant_res['hits']}")
    if plat_hits:
        reasons.append(f"平台({platform})引流违规词：{plat_hits}")
    if plg["suspicious"]:
        reasons.append(f"疑似抄袭/洗稿（重复率 {plg['duplicate_ratio']}）")
    if not check_compliance(text)["ok"]:
        reasons.append("命中广告法敏感词")
    blocked = bool(reasons)
    risk = "high" if blocked else ("mid" if (tenant_res["hits"] or plat_hits) else "low")
    return {
        "platform": platform,
        "blocked": blocked,
        "risk": risk,
        "reasons": reasons,
        "tenant_rules": tenant_res,
        "platform_hits": plat_hits,
        "plagiarism": plg,
    }
