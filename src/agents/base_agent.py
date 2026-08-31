"""子 Agent 抽象基类。"""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..core.graph.state import GeoState
from .capabilities import caps_of


class BaseAgent(ABC):
    name: str = "base"
    # 工具能力（见 agents/capabilities.AGENT_CAPABILITIES）
    capabilities: list[str] = []

    def __init__(self):
        self.capabilities = caps_of(self.name)

    @abstractmethod
    def run(self, state: GeoState) -> GeoState:
        raise NotImplementedError

    def _call_tool(self, name: str, **kwargs):
        """经统一工具注册表调用，并施加本 Agent 的能力门禁（M10 能力门禁落地）。"""
        from ..tools.registry import call_tool

        return call_tool(name, agent_caps=self.capabilities, **kwargs)

    def _log(self, state: GeoState, message: str) -> None:
        state.setdefault("messages", []).append({"role": "system", "content": f"[{self.name}] {message}"})
        state["current_agent"] = self.name
