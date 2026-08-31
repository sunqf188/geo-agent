"""MCP Server 适配器（零依赖占位 + 真实启用 seam）。

- 若环境安装 `mcp` 包，则构建真实 MCP Server，将平台能力（AI搜索查询 / GEO诊断 / 子Agent运行）
  暴露为标准 MCP tools，供其它 Agent/IDE（如 OpenCode）即插即用调用。
- 未安装 `mcp` 时返回 MockMCPServer，仅承载工具定义用于自检，不启动 stdio 服务。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

try:
    from mcp.server import Server  # type: ignore

    _HAS_MCP = True
except Exception:  # pragma: no cover - 依赖可选
    _HAS_MCP = False

# 暴露给 MCP 的工具定义（供外部 Agent 发现）
TOOL_DEFS: List[Dict[str, Any]] = [
    {
        "name": "ai_search_query",
        "description": "查询各 AI 引擎对某品牌的提及与排名",
        "input_schema": {"brand": "string", "question": "string", "engine": "string"},
    },
    {
        "name": "geo_diagnostic",
        "description": "评估文本/页面的 GEO 友好度评分",
        "input_schema": {"text": "string", "url": "string"},
    },
    {
        "name": "run_agent",
        "description": "运行指定子 Agent（如 geo_optimization）",
        "input_schema": {"agent": "string", "business": "object"},
    },
]


class MockMCPServer:
    """无 mcp 依赖时的占位 Server，用于工具定义自检。"""

    name = "geo-agent-platform"

    def list_tools(self) -> List[Dict[str, Any]]:
        return TOOL_DEFS

    def run(self) -> None:  # pragma: no cover - 需真实依赖
        raise NotImplementedError("未安装 mcp 包；`pip install '.[mcp]'` 后启用真实 stdio 服务")


def build_server():
    if not _HAS_MCP:
        return MockMCPServer()

    server = Server("geo-agent-platform")

    @server.list_tools()
    async def _list():
        return TOOL_DEFS

    @server.call_tool()
    async def _call(name: str, arguments: Dict[str, Any]):
        from src.tools.registry import call_tool

        if name == "run_agent":
            from src.core.graph.supervisor import Orchestrator

            orch = Orchestrator()
            state = {"business": arguments.get("business"), "messages": []}
            result = orch.run_single(arguments["agent"], state)
            return result
        return call_tool(name, **arguments)

    return server


def serve() -> None:  # pragma: no cover - 入口
    srv = build_server()
    if isinstance(srv, MockMCPServer):
        raise NotImplementedError("未安装 mcp 包；`pip install '.[mcp]'` 后启用")
    srv.run()
