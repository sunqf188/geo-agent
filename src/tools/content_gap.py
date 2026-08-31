"""内容缺口诊断（P3/B，模块一）：比对「用户问题词」与「已有内容/FAQ 覆盖」，输出未覆盖清单。"""
from __future__ import annotations

from typing import Dict, List


def diagnose_gap(candidate_questions: List[str], covered_texts: List[str]) -> List[str]:
    """返回未被现有内容/FAQ 覆盖的候选问题。"""
    covered = [c for c in (covered_texts or []) if c]
    gaps: List[str] = []
    for q in candidate_questions:
        q = (q or "").strip()
        if not q:
            continue
        hit = any(q in ct or ct in q for ct in covered)
        if not hit and q not in gaps:
            gaps.append(q)
    return gaps
