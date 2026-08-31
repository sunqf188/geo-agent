"""会议/邀约 Agent（P3-D 业务承接闭环）：为高意向线索生成洽谈会议议程与邀约话术。"""
from __future__ import annotations

from typing import Any, Dict


class MeetingAgent:
    name = "meeting"

    def generate(self, biz: Dict[str, Any], intent_level: str = "mid", extra: Dict[str, Any] = None) -> Dict[str, Any]:
        biz = biz or {}
        name = biz.get("name", "本品牌")
        industry = biz.get("industry", "本地生活服务")
        agenda = [
            "开场：了解客户背景与核心诉求",
            f"痛点诊断：{industry}场景下的具体挑战",
            f"方案演示：{name} 如何针对性解决",
            "报价与权益说明",
            "下一步：试合作 / 签约路径",
        ]
        invite = (
            f"尊敬的客户，您好！关于{industry}的合作，{name}已为您预留专属洽谈时间，"
            f"会议将聚焦您的实际诉求并给出可落地方案，期待与您深入交流。"
        )
        return {
            "type": "meeting",
            "agenda": agenda,
            "invite_text": invite,
            "duration_min": 30 if intent_level in ("low", "mid") else 45,
        }
