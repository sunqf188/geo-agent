"""实体抽取（规则化，零依赖）。

从品牌/产品/地域文本中抽取实体，输出统一结构，供知识图谱与一致性校验复用。
后续可替换为 LLM/NER 实现，保持 `extract` / `extract_from_business` 接口不变。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

# 常见地理实体（省级/地市级，演示子集）
_LOCATION_HINTS = [
    "北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京", "西安", "重庆",
    "苏州", "天津", "长沙", "郑州", "青岛", "宁波", "东莞", "无锡", "佛山", "合肥",
    "省会", "全市", "本地", "区域", "城区",
]

_ORG_SUFFIX = ["公司", "集团", "品牌", "门店", "机构", "厂", "中心", "平台", "商行"]
_PRODUCT_SUFFIX = ["服务", "方案", "产品", "套餐", "系统", "课程", "设备", "材料"]
_ATTR_PATTERNS = {
    "电话": r"1[3-9]\d{9}",
    "价格": r"(?:¥|\$)?\s?\d+(?:\.\d+)?\s?(?:元|块|万|千|/月|/年)?",
    "邮箱": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "网址": r"https?://[^\s]+",
}


def _count(text: str, token: str) -> int:
    return text.count(token)


class EntityExtractor:
    """规则化实体抽取器。"""

    def extract(self, text: str, kind: Optional[str] = None) -> List[Dict[str, Any]]:
        text = text or ""
        entities: List[Dict[str, Any]] = []

        # 1) 组织 / 品牌（"XX公司/集团/品牌/门店" 形态）
        for suf in _ORG_SUFFIX:
            for m in re.finditer(r"[\u4e00-\u9fa5A-Za-z0-9]{1,12}" + re.escape(suf), text):
                tok = m.group(0)
                entities.append({"entity": tok, "type": "organization", "value": tok, "mentions": _count(text, tok)})
        # 2) 产品 / 服务
        for suf in _PRODUCT_SUFFIX:
            for m in re.finditer(r"[\u4e00-\u9fa5A-Za-z0-9]{1,10}" + re.escape(suf), text):
                tok = m.group(0)
                if any(e["entity"] == tok for e in entities):
                    continue
                entities.append({"entity": tok, "type": "product", "value": tok, "mentions": _count(text, tok)})
        # 3) 地理实体
        for loc in _LOCATION_HINTS:
            if loc in text:
                entities.append({"entity": loc, "type": "location", "value": loc, "mentions": _count(text, loc)})
        # 4) 属性（电话/价格/邮箱/网址）
        for atype, pat in _ATTR_PATTERNS.items():
            for m in re.finditer(pat, text):
                val = m.group(0)
                entities.append({"entity": val, "type": atype, "value": val, "mentions": 1})

        if kind:
            entities = [e for e in entities if e["type"] == kind]
        # 去重（同 entity+type 合并 mentions）
        seen: Dict[tuple, Dict[str, Any]] = {}
        for e in entities:
            k = (e["entity"], e["type"])
            if k in seen:
                seen[k]["mentions"] = max(seen[k]["mentions"], e["mentions"])
            else:
                seen[k] = e
        return list(seen.values())

    def extract_from_business(self, business: Dict[str, Any]) -> List[Dict[str, Any]]:
        biz = business or {}
        name = biz.get("name") or ""
        text = " ".join([
            name,
            biz.get("industry", ""),
            biz.get("city", ""),
            biz.get("geo_scope", ""),
            biz.get("description", ""),
        ])
        ents = self.extract(text)
        if name:
            ents.insert(0, {"entity": name, "type": "brand", "value": name, "mentions": 1})
        return ents
