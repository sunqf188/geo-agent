"""拓词 4-Agent · 编排父 Agent：依次调度 勘探→模拟→评估→分级 完成 1 主词→多问题词扩展。"""
from __future__ import annotations

from typing import Any, Dict, List

from ..core.graph.state import GeoState
from .base_agent import BaseAgent


class KeywordExpansionAgent(BaseAgent):
    name = "keyword_expansion"

    def _orch(self):  # type: ignore[no-redef]
        if not hasattr(self, "_orch_inst"):
            from ..core.graph.supervisor import Orchestrator

            self._orch_inst = Orchestrator()
        return self._orch_inst

    def run(self, state: GeoState) -> GeoState:
        orch = self._orch()
        for name in ("kw_explorer", "kw_simulator", "kw_evaluator", "kw_grader"):
            state = orch.run_single(name, state)
        ek = state.get("expanded_keywords", {})
        self._log(state, f"拓词完成，共 {ek.get('total', 0)} 个问题词")
        return state
