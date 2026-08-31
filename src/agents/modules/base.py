"""模块子 Agent 基类。

每个主功能模块对应一个专属 Agent（见 modules/ 下 6 个实现），它：
- 接收「用户指令」(InstructionTask + action)
- 调度底层功能 Agent（Orchestrator.run_single）完成具体工作
- 可被调度中枢以高优（用户指令）或低优（自动任务）方式驱动
"""
from __future__ import annotations

from typing import Any, Dict, List

from ...core.graph.state import BusinessProfile, GeoState


class ModuleAgent:
    module_key: str = "base"
    display_name: str = "基础模块"
    description: str = ""
    # 控制台展示的可用指令动作 -> 调度的功能 Agent 列表
    action_map: Dict[str, List[str]] = {}
    default_agents: List[str] = []

    def __init__(self) -> None:
        # 延迟导入，避免与 Orchestrator 的循环依赖
        from ...core.graph.supervisor import Orchestrator

        self._orch = Orchestrator()

    def _business_state(self) -> GeoState:
        from ...memory.store import get_business

        biz = get_business() or {}
        bp: BusinessProfile = {
            "name": biz.get("name", "演示商家"),
            "industry": biz.get("industry", ""),
            "city": biz.get("city", ""),
            "geo_scope": biz.get("geo_scope", ""),
            "description": biz.get("description", ""),
            "merchant_id": int(biz.get("merchant_id", 0) or 0),
        }
        return {"task_id": "module", "business": bp, "messages": []}

    def _run(self, agent_name: str, **extra: Any) -> Dict[str, Any]:
        state = self._business_state()
        state.update(extra)
        try:
            out = self._orch.run_single(agent_name, state, module_key=self.module_key)
        except Exception as e:  # 单 Agent 失败不应拖垮整个模块指令
            return {"agent": agent_name, "error": str(e)}
        keys = (
            "keywords", "contents", "geo_report", "aeo_report", "attribution",
            "distribution", "quality_gate", "report", "media", "agency_material",
            "geo_marketing", "aio_profile", "leads", "errors", "error",
        )
        return {k: out[k] for k in keys if k in out and out.get(k) is not None}

    def run_agents(self, names: List[str]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for n in names:
            out[n] = self._run(n)
        return out

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        names = self.action_map.get(action, self.default_agents)
        return {
            "module": self.module_key,
            "action": action,
            "result": self.run_agents(names),
        }

    def run_auto(self) -> Dict[str, Any]:
        """周期自动任务（低优车道）：默认执行默认动作集，子类按需覆盖。"""
        return {
            "module": self.module_key,
            "action": "auto",
            "result": self.run_agents(self.default_agents),
        }
