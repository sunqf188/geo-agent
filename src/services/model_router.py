"""动态路由机制（G6 大小脑架构）：按任务复杂度在运行时自动切换大/小模型。

- 大脑（大模型 reasoning）：复杂策略/深度创作/质量反思。
- 小脑（小模型角色）：脏活累活（抽取/清洗/翻译/摘要/批量生成）。
- estimate_complexity：从文本长度、专业领域触发词、多步/代码/schema 信号估算 0-1 复杂度。
- select_role：复杂度 >= settings.dynamic_route_threshold 返回 "reasoning"（大模型），否则返回小模型角色。
- get_llm_dynamic：直接返回对应 LLM，供模块在「脏活/复杂活」之间自动切换。
"""
from __future__ import annotations

from typing import Any, Dict

from ..core.config import settings
from ..core.llm.factory import get_llm

# 复杂度触发词：命中越多越倾向大模型
_COMPLEX_SIGNALS = [
    "策略", "规划", "深度", "改写", "评估", "反思", "分析", "实体", "语义网络",
    "引用", "权威", "大纲", "方案", "推理", "优化", "根因", "创意", "研究",
]
# 小模型信号：命中越多越倾向小模型（格式化/脏活）
_SIMPLE_SIGNALS = [
    "抽取", "清洗", "格式化", "翻译", "摘要", "slug", "标签", "meta", "提取",
    "批量", "转写", "压缩", "归一化", "校验",
]


def estimate_complexity(task: Dict[str, Any]) -> float:
    """估算任务复杂度 0-1（越高越应走大模型）。

    task: {"text":<str>, "action":<str>, "multi_step":<bool>, "domain":<str>, "needs_schema":<bool>}
    """
    task = task or {}
    text = str(task.get("text") or task.get("query") or task.get("content") or "")
    score = 0.0
    # 1) 文本长度：>=1500 字显著偏复杂
    length = len(text)
    if length > 1500:
        score += 0.35
    elif length > 500:
        score += 0.15
    # 2) 专业领域触发词（命中越多越倾向大模型）
    hits = sum(1 for w in _COMPLEX_SIGNALS if w in text)
    score += min(0.5, hits * 0.1)
    if hits >= 3:  # 多个专业信号叠加，显著提升复杂度
        score += 0.15
    # 3) 简单/格式化信号（抑制复杂度）
    simple_hits = sum(1 for w in _SIMPLE_SIGNALS if w in text)
    score -= min(0.3, simple_hits * 0.06)
    # 4) 结构化信号
    if task.get("multi_step"):
        score += 0.15
    if task.get("needs_schema") or "json-ld" in text.lower() or "schema" in text.lower():
        score += 0.15
    if task.get("action") in ("create_content", "expand_keywords", "auto_attribution", "recommend_plan"):
        score += 0.1
    return max(0.0, min(1.0, score))


def select_role(task: Dict[str, Any], module_key: str | None = None, small_role: str = "classification") -> str:
    """按复杂度选择角色：超阈值走大模型 reasoning，否则小模型 small_role。"""
    if estimate_complexity(task) >= settings.dynamic_route_threshold:
        return "reasoning"
    return small_role


def get_llm_dynamic(task: Dict[str, Any], module_key: str | None = None, small_role: str = "classification"):
    """返回按复杂度动态选型的 LLM 实例（封装 factory.get_llm）。"""
    role = select_role(task, module_key, small_role)
    return get_llm(module_key, role=role)


def preview(task: Dict[str, Any], module_key: str | None = None, small_role: str = "classification") -> Dict[str, Any]:
    """供 UI/接口展示：某任务的复杂度、阈值、路由角色。"""
    comp = estimate_complexity(task)
    role = "reasoning" if comp >= settings.dynamic_route_threshold else small_role
    return {
        "complexity": round(comp, 3),
        "threshold": settings.dynamic_route_threshold,
        "route": "large_model" if role == "reasoning" else "small_model",
        "role": role,
        "module_key": module_key,
    }
