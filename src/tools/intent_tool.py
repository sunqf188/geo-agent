"""搜索意图标签库（P2/T5，旗引特色）：将用户问题归类为 导航/信息/交易/对比 等意图。"""
from __future__ import annotations

from typing import Dict

_NAV = ["是什么", "干嘛", "介绍", "怎么样", "干嘛的"]
_INFO = ["哪家", "推荐", "排行", "去哪", "怎么", "如何", "哪里", "吗", "？", "?"]
_TRANS = ["价格", "多少钱", "优惠", "买", "预订", "预约", "营业时间", "地址", "电话"]
_COMPARE = ["对比", "和", "vs", "区别", "测评", "哪个好", "比较"]

_TAG_MAP = {
    "导航型": _NAV,
    "交易型": _TRANS,
    "对比型": _COMPARE,
    "信息型": _INFO,
}


def tag_intent(question: str) -> str:
    q = question or ""
    for tag, kws in _TAG_MAP.items():
        if any(k in q for k in kws):
            return tag
    return "信息型"
