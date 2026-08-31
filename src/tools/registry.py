"""自定义工具注册表（对应参考架构的 Custom Tools 框架）。

提供统一的 Tool 元数据（名称/描述/所需能力/执行函数），支持按名调用与能力门禁。
现有 tools/* 模块仍可被直接 import 调用；本注册表作为「工具框架」层，便于动态装配、
未来热重载与 Agent 能力校验。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

# Agent 能力标签
CAP_READ = "read"
CAP_WEBFETCH = "webfetch"
CAP_WRITE = "write"
CAP_BASH = "bash"


@dataclass
class Tool:
    name: str
    description: str
    required_caps: List[str] = field(default_factory=list)
    execute: Optional[Callable] = None


_REGISTRY: Dict[str, Tool] = {}


def register(
    name: str,
    description: str,
    execute: Callable | None = None,
    required_caps: Optional[List[str]] = None,
) -> Tool:
    tool = Tool(name=name, description=description, required_caps=required_caps or [], execute=execute)
    _REGISTRY[name] = tool
    return tool


def get_tool(name: str) -> Tool:
    if name not in _REGISTRY:
        raise KeyError(f"未知工具: {name}")
    return _REGISTRY[name]


def list_tools() -> List[str]:
    return list(_REGISTRY.keys())


def call_tool(name: str, agent_caps: Optional[List[str]] = None, **kwargs):
    """调用工具；若提供 agent_caps，则做能力门禁校验。"""
    tool = get_tool(name)
    if agent_caps is not None and tool.required_caps:
        missing = [c for c in tool.required_caps if c not in agent_caps]
        if missing:
            raise PermissionError(f"Agent 缺少能力 {missing}，无法调用工具 {name}")
    if tool.execute is None:
        raise NotImplementedError(f"工具 {name} 未绑定执行函数")
    return tool.execute(**kwargs)


def register_builtin_tools() -> None:
    """将现有 tools/* 注册进框架（幂等）。geo_diagnostic 在 G2 注册。"""
    from . import channel_tool, geo_diagnostic, geo_tool, multimodal_tool, search_tool

    if "ai_search_query" not in _REGISTRY:
        register(
            "ai_search_query",
            "查询 AI 引擎品牌提及与排名（适配器）",
            execute=search_tool.probe_mention,
            required_caps=[CAP_WEBFETCH],
        )
    if "content_publish" not in _REGISTRY:
        register(
            "content_publish",
            "多平台内容分发与排期",
            execute=channel_tool.publish,
            required_caps=[CAP_WRITE],
        )
    if "geo_analyze" not in _REGISTRY:
        register(
            "geo_analyze",
            "地理商圈/人群标签分析",
            execute=geo_tool.geo_analyze,
            required_caps=[CAP_READ],
        )
    if "multimodal_generate" not in _REGISTRY:
        register(
            "multimodal_generate",
            "多模态素材生成（图文/视频/配音）",
            execute=multimodal_tool.generate_image,
            required_caps=[CAP_WRITE],
        )
    if "geo_diagnostic" not in _REGISTRY:
        register(
            "geo_diagnostic",
            "GEO 友好度诊断评分（FAQ/引用/标题/结构）",
            execute=geo_diagnostic.score_document,
            required_caps=[CAP_READ],
        )
