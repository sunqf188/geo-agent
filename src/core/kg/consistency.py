"""一致性校验（P0/T0.1）：跨文档排查同一属性的矛盾表述（如电话/价格不一致）。"""
from __future__ import annotations

from typing import Any, Dict, List

# 参与一致性比对的属性类（同一属性类型在不同文档出现不同取值即视为矛盾）
_ATTR_TYPES = ("电话", "价格", "邮箱", "网址")


class ConsistencyCheck:
    """对多个文档抽取的实体做一致性比对。"""

    def check(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """documents: [{"doc_id": str, "entities": [{"entity","type","value"}]}, ...]

        同一属性类型（电话/价格/邮箱/网址）在不同文档中出现不同取值时，判定为不一致。
        """
        by_type: Dict[str, Dict[str, List[str]]] = {t: {} for t in _ATTR_TYPES}
        for doc in documents:
            doc_id = doc.get("doc_id", "?")
            for ent in doc.get("entities", []):
                etype = ent.get("type")
                value = ent.get("value")
                if etype in by_type and value:
                    by_type[etype].setdefault(value, []).append(doc_id)

        issues: List[Dict[str, Any]] = []
        for etype, values in by_type.items():
            if len(values) > 1:
                issues.append({
                    "type": etype,
                    "conflict": [{"value": v, "docs": ds} for v, ds in values.items()],
                    "severity": "high" if etype in ("电话", "邮箱") else "medium",
                })
        return issues
