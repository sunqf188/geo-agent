"""分发运营模块：全渠道一键分发、机构内容生成、城市分站搭建（含外部集成适配）。"""
from __future__ import annotations

from .base import ModuleAgent


class DistributionModule(ModuleAgent):
    module_key = "distribution"
    display_name = "分发运营"
    description = "将内容一键分发至多平台与自媒矩阵，生成机构合作素材与城市分站内容。"
    action_map = {
        "publish_media": [],  # 由 _publish 自定义处理（自媒体发布适配）
        "one_click_distribute": ["content_distribution", "agency_material"],
        "generate_city_substation": [],  # 由 _substation 自定义处理（城市分站）
        "plan_schedule": [],  # 由 _plan 自定义处理（P3/I 智能发布调度）
        "sync_seo": [],  # 由 _sync_seo 自定义处理（P4-6 官媒+官网 SEO 联动）
        "enqueue": [],  # 由 _enqueue 自定义处理（P7-A 排期发布闭环）
        "queue": [],  # 由 _queue 自定义处理（P7-A 发布队列查看）
    }
    default_agents = ["content_distribution", "agency_material"]

    def run_instruction(self, instruction: dict) -> dict:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        if action == "publish_media":
            return self._publish(instruction)
        if action == "generate_city_substation":
            return self._substation()
        if action == "plan_schedule":
            return self._plan(instruction)
        if action == "sync_seo":
            return self._sync_seo(instruction)
        if action == "enqueue":
            return self._enqueue(instruction)
        if action == "queue":
            return self._queue(instruction)
        return super().run_instruction(instruction)

    def _plan(self, instruction: dict) -> dict:
        from ...memory.store import get_last_state
        from ...tools.schedule_planner import plan_schedule

        payload = instruction.get("payload") or {}
        last = get_last_state() or {}
        contents = payload.get("contents") or (last.get("contents") or [{}])
        strategy = payload.get("strategy", "balanced")
        return {
            "module": self.module_key,
            "action": "plan_schedule",
            "result": plan_schedule(contents, strategy=strategy),
        }

    def _publish(self, instruction: dict) -> dict:
        from ...integrations.publish import MediaPublisher
        from ...memory.store import get_business, get_last_state

        payload = instruction.get("payload") or {}
        last = get_last_state() or {}
        content = payload.get("content") or (last.get("contents") or [{}])[0]
        platforms = payload.get("platforms")
        publisher = MediaPublisher()
        return {
            "module": self.module_key,
            "action": "publish_media",
            "result": publisher.publish(content, platforms),
        }

    def _substation(self) -> dict:
        from ...integrations.geo import CitySubstation
        from ...memory.store import get_business

        biz = get_business() or {}
        sub = CitySubstation()
        return {
            "module": self.module_key,
            "action": "generate_city_substation",
            "result": sub.generate(biz.get("city", "杭州"), biz),
        }

    def _sync_seo(self, instruction: dict) -> dict:
        from ...integrations.publish import MediaPublisher
        from ...memory.store import get_last_state

        payload = instruction.get("payload") or {}
        last = get_last_state() or {}
        content = payload.get("content") or (last.get("contents") or [{}])[0]
        publisher = MediaPublisher()
        return {
            "module": self.module_key,
            "action": "sync_seo",
            "result": publisher.sync_seo(content),
        }

    def _enqueue(self, instruction: dict) -> dict:
        from ...memory.store import get_business
        from ...services.publish_schedule import enqueue, smart_schedule

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        payload = instruction.get("payload") or {}
        items = payload.get("items") or []
        # 支持批量多平台同时发布
        if isinstance(items, dict):
            items = [items]
        ids: list = []
        for it in items:
            platform = it.get("platform", "")
            content = it.get("content", "")
            when = it.get("schedule_at")
            if not when and payload.get("smart"):
                when = smart_schedule(platform)
            ids.append(enqueue(content, platform, mid, when))
        return {"module": self.module_key, "action": "enqueue", "result": {"task_ids": ids, "smart": bool(payload.get("smart"))}}

    def _queue(self, instruction: dict) -> dict:
        from ...memory.store import get_business
        from ...services.publish_schedule import list_queue

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        payload = instruction.get("payload") or {}
        return {
            "module": self.module_key,
            "action": "queue",
            "result": {"tasks": list_queue(mid, payload.get("status"))},
        }
