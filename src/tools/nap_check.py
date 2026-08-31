"""NAP 一致性跨平台检测（P3/C，模块一/品达优势）：比对各平台登记的名称/地址/电话与品牌基准。"""
from __future__ import annotations

from typing import Any, Dict, List


def check_nap(registry: Dict[str, Dict[str, str]], reference: Dict[str, str]) -> List[Dict[str, Any]]:
    """registry: {平台: {name,address,phone}}；reference: 品牌基准 NAP。返回不一致项。"""
    issues: List[Dict[str, Any]] = []
    for platform, nap in (registry or {}).items():
        for field in ("name", "address", "phone"):
            ref = (reference or {}).get(field, "")
            val = (nap or {}).get(field, "")
            if ref and val and val != ref:
                issues.append({
                    "platform": platform,
                    "field": field,
                    "expected": ref,
                    "actual": val,
                    "suggestion": f"将 {platform} 的{field}由「{val}」修正为「{ref}」",
                })
    return issues
