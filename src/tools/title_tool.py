"""标题黄金组合生成器（P4-1，模块三）：按『地域词+核心词+价值点』公式产出高召回标题。"""
from __future__ import annotations

from typing import Dict, List


def generate_title(industry: str = "", core: str = "", value: str = "", geo: str = "") -> Dict[str, str]:
    head = (geo or "") + (core or industry or "")
    variants: List[str] = []
    if head and value:
        variants.append(f"{head}｜{value}首选")
        variants.append(f"{value}的{head}怎么样")
    elif head:
        variants.append(f"{head}服务推荐")
    else:
        variants.append("品牌优质服务推荐")
    return {
        "title": variants[0],
        "formula": "地域词+核心词+价值点",
        "variants": variants,
    }
