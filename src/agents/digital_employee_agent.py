"""数字员工 Agent（P3-D 业务承接闭环）：将高意向咨询转化为「7x24 数字员工」人设与话术脚本。

不直接依赖大模型（模板 + 商家画像），保证零依赖可跑；真实场景可替换为 LLM 生成。
"""
from __future__ import annotations

from typing import Any, Dict


class DigitalEmployeeAgent:
    name = "digital_employee"

    def generate(self, biz: Dict[str, Any], intent_level: str = "mid", extra: Dict[str, Any] = None) -> Dict[str, Any]:
        biz = biz or {}
        name = biz.get("name", "本品牌")
        industry = biz.get("industry", "本地生活服务")
        city = biz.get("city", "本地")
        channels = extra.get("channels") if extra else None
        channels = channels or ["微信私域", "抖音私信", "官网AI客服", "小红书评论"]
        persona = (
            f"【{name}·{city}{industry}数字员工】专业、热情、懂本地。\n"
            f"人设：熟悉{industry}全场景，能即时答疑、引导下单与预约，永不掉线。"
        )
        scripts = [
            f"用户问「{name}在{city}有门店吗？」→ 回复：「有的～{name}在{city}设有门店，"
            f"您方便的区域我可以直接帮您预约，留个联系方式我安排专员跟进？」",
            f"用户问「怎么收费？」→ 回复：「{industry}项目按需求定制，我根据您的情况给一份方案，"
            f"方便留个微信吗？」",
            "高意向用户 → 自动触发「预约/留资」话术并写入 CRM 线索，分配给对应跟进人。",
        ]
        return {
            "type": "digital_employee",
            "persona": persona,
            "channels": channels,
            "scripts": scripts,
            "deploy_hint": "建议接入微信/抖音私域与官网 AI 客服，实现 7x24 自动承接。",
        }
