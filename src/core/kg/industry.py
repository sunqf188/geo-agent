"""行业语义库（P3/E，模块二/品达优势）：垂直行业术语字典，增强实体行业属性识别。"""
from __future__ import annotations

from typing import Dict, List

INDUSTRY_TERMS: Dict[str, List[str]] = {
    "工业": ["数控机床", "轴承", "伺服电机", "PLC", "变频器", "联轴器", "热处理", "公差", "工况", "产线"],
    "跨境": ["HS编码", "报关", "海外仓", "FBA", "退税", "结汇", "合规认证", "CE", "FDA", "亚马逊"],
    "餐饮": ["翻台率", "客单价", "招牌菜", "供应链", "门店", "堂食", "外卖"],
    "本地生活": ["商圈", "到店", "留资", "同城", "门店", "复购"],
}


def enrich_entities(entities: List[Dict[str, str]], industry: str = "") -> List[Dict[str, str]]:
    """为实体打上行业语义标签（命中行业术语则标记 industry_term）。"""
    terms = set(INDUSTRY_TERMS.get(industry, []))
    out = []
    for e in entities:
        ent = dict(e)
        if terms & {e["entity"]}:
            ent["industry_term"] = True
        out.append(ent)
    return out
