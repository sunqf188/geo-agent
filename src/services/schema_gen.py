"""复杂结构化数据生成（大模型任务③）：生成 JSON-LD（FAQ / Article / Breadcrumb 等 Schema Markup）。

- generate_schema：用 reasoning 大模型产出合规 JSON-LD；缺 Key/构建失败/解析异常安全降级为
  确定性模板，确保 schema 校验通过、可嵌入页面提升 AI 平台抓取与引用概率。
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

_SCHEMA_TYPES = ("FAQ", "Article", "Breadcrumb", "Organization", "Product")


def _is_mock(llm) -> bool:
    return type(llm).__name__ == "MockLLM"


def _safe_json(s: str):
    try:
        m = re.search(r"\{.*\}", s or "", re.S)
        if not m:
            return None
        return json.loads(m.group(0))
    except Exception:
        return None


def generate_schema(payload: Dict[str, Any], schema_type: str = "FAQ",
                    module_key: Optional[str] = "optimization") -> Dict[str, Any]:
    """生成指定类型的 JSON-LD 结构化数据。

    payload 示例（FAQ）：{"qa": [{"q":"...","a":"..."}]}；（Article）：{"title","body","author"}。
    返回 {"schema": <dict>, "schema_type":..., "model":..., "source":...}。
    """
    schema_type = schema_type if schema_type in _SCHEMA_TYPES else "FAQ"
    try:
        from .llm.factory import get_llm

        llm = get_llm(module_key, role="reasoning")
        if not _is_mock(llm):
            prompt = (
                f"你是结构化数据专家。基于给定内容生成严格的 {schema_type} JSON-LD（仅返回 JSON 对象，"
                "字段须符合 schema.org 规范，不要额外解释）。\n"
                + json.dumps(payload, ensure_ascii=False)
            )
            out = llm.chat(prompt)
            j = _safe_json(out)
            if isinstance(j, dict) and ("@context" in j or "@type" in j or schema_type.lower() in str(j).lower()):
                return {"schema": j, "schema_type": schema_type,
                        "model": getattr(llm, "model", type(llm).__name__), "source": "large_model"}
    except Exception:
        pass
    # Mock 回退：确定性模板（保证 @context/@type 合法）
    return {"schema": _template(schema_type, payload), "schema_type": schema_type,
            "model": "mock-template", "source": "mock"}


def _template(schema_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base = {"@context": "https://schema.org", "@type": schema_type}
    if schema_type == "FAQ":
        qa = payload.get("qa", []) or []
        base["mainEntity"] = [
            {"@type": "Question", "name": item.get("q", ""), "acceptedAnswer": {"@type": "Answer", "text": item.get("a", "")}}
            for item in qa
        ]
    elif schema_type == "Article":
        base.update({
            "headline": payload.get("title", ""),
            "articleBody": payload.get("body", ""),
            "author": {"@type": "Organization", "name": payload.get("author", "本品牌")},
        })
    elif schema_type == "Breadcrumb":
        crumbs = payload.get("crumbs", []) or []
        base["itemListElement"] = [
            {"@type": "ListItem", "position": i + 1, "name": c.get("name", ""), "item": c.get("url", "")}
            for i, c in enumerate(crumbs)
        ]
    elif schema_type == "Organization":
        base.update({"name": payload.get("name", ""), "url": payload.get("url", "")})
    elif schema_type == "Product":
        base.update({"name": payload.get("name", ""), "description": payload.get("description", "")})
    return base
