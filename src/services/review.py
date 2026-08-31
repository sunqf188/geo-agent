"""审核层（抗幻觉 / E-E-A-T 复核）：大模型对关键产出做权威性与事实性复核（指南大模型任务⑥）。

- review_factual：基于 E-E-A-T（经验/专业/权威/可信）清单评估文本，硬红线复用合规规则引擎
  （compliance_rules.evaluate，速度/准确率优于小模型，按「已更优则忽略」原则不替换）。
- 真实大模型（reasoning 角色）优先；缺 Key/构建失败/解析异常安全降级为规则启发式，保证可跑。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_EEAT_CHECKS = [
    ("经验性", "是否体现真实使用经验或一手信息（避免纯拼凑）"),
    ("专业性", "表述是否专业、准确，无常识性错误"),
    ("权威性", "是否引用可核验的信源/资质/数据，而非空泛断言"),
    ("可信度", "是否存在绝对化承诺、未经证实的功效或夸大表述"),
]


def _is_mock(llm) -> bool:
    return type(llm).__name__ == "MockLLM"


def _safe_json(s: str):
    try:
        m = re.search(r"\{.*\}", s or "", re.S)
        if not m:
            return None
        import json

        return json.loads(m.group(0))
    except Exception:
        return None


def review_factual(text: str, sources: Optional[List[str]] = None,
                   module_key: Optional[str] = None) -> Dict[str, Any]:
    """对文本做 E-E-A-T 事实性复核，返回 {passed, score, issues, suggestions, source}。"""
    text = (text or "").strip()
    if not text:
        return {"passed": False, "score": 0.0, "issues": ["空内容"], "suggestions": [],
                "model": "mock-rule", "source": "mock"}

    # 硬红线：复用既有合规规则引擎（优于小模型，保留）
    redline: List[str] = []
    try:
        from .compliance_rules import evaluate

        ev = evaluate(text, tenant_id=None, merchant_id=0)
        redline = [h["pattern"] for h in ev.get("hits", [])]
    except Exception:
        pass

    # 软性 E-E-A-T 评估：真实大模型优先
    try:
        from .llm.factory import get_llm

        llm = get_llm(module_key, role="reasoning")
        if not _is_mock(llm):
            checklist = "\n".join(f"{i+1}. {name}：{desc}" for i, (name, desc) in enumerate(_EEAT_CHECKS))
            prompt = (
                "你是内容审核专家。按 E-E-A-T 原则评估以下文本，仅返回 JSON："
                '{"score":0-1,"issues":[<问题>],"suggestions":[<建议>]}\n'
                f"评估维度：\n{checklist}\n"
                + (f"参考信源：{sources}\n" if sources else "")
                + f"文本：{text}"
            )
            out = llm.chat(prompt)
            j = _safe_json(out)
            if j and "score" in j:
                issues = list(j.get("issues", [])) + redline
                score = float(j.get("score", 0.8))
                return {
                    "passed": score >= 0.6 and not redline,
                    "score": score,
                    "issues": issues,
                    "suggestions": j.get("suggestions", []),
                    "redline": redline,
                    "model": getattr(llm, "model", type(llm).__name__),
                    "source": "large_model",
                }
    except Exception:
        pass

    # Mock 回退：基于红线 + 简单启发式（绝对化词、无信源）
    issues = list(redline)
    suggestions: List[str] = []
    abs_words = ["第一", "最", "100%", " guaranteed", "绝对", "包治", "包过", "稳赚"]
    if any(w in text for w in abs_words):
        issues.append("含绝对化/承诺性表述，存在夸大风险")
        suggestions.append("弱化绝对化表述，改用可核验的限定说法")
    if not sources and ("据" in text or "研究" in text or "数据" in text):
        issues.append("含数据/研究引用但未提供可核验信源")
        suggestions.append("补充引用来源或移除未证实的数据断言")
    score = 0.9 if not issues else max(0.4, 0.9 - 0.15 * len(issues))
    return {
        "passed": score >= 0.6 and not redline,
        "score": score,
        "issues": issues,
        "suggestions": suggestions,
        "redline": redline,
        "model": "mock-rule",
        "source": "mock",
    }
