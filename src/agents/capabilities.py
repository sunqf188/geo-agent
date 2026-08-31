"""Agent 能力矩阵（对应参考架构的 researcher/writer/monitor 角色权限分级）。

与业务 RBAC（超管/运营/代理/商家）解耦：此处描述「Agent 可使用哪些工具能力」。
未来可在工具调用处做强制门禁（见 tools/registry.ToolGate）。
"""
from __future__ import annotations

from ..tools.registry import CAP_BASH, CAP_READ, CAP_WEBFETCH, CAP_WRITE

# 角色模板
ROLE_RESEARCHER = [CAP_READ, CAP_WEBFETCH]
ROLE_WRITER = [CAP_READ, CAP_WRITE]
ROLE_MONITOR = [CAP_READ, CAP_BASH]

# Agent 名 -> 能力列表
AGENT_CAPABILITIES: dict[str, list[str]] = {
    # researcher 类：只读 + 联网检索
    "keyword_mining": ROLE_RESEARCHER,
    "geo_optimization": ROLE_RESEARCHER,
    "aeo_optimization": ROLE_RESEARCHER,
    # writer 类：读写
    "content_generation": ROLE_WRITER,
    "multimodal_generation": ROLE_WRITER,
    "agency_material": ROLE_WRITER,
    # monitor 类：只读 + 执行
    "customer_service": ROLE_RESEARCHER,
    "aio_interaction": ROLE_RESEARCHER,
    "geo_marketing": ROLE_RESEARCHER,
    "content_distribution": ROLE_WRITER,
    "attribution": ROLE_MONITOR,
    "delivery_optimization": ROLE_MONITOR,
    "effect_review": ROLE_MONITOR,
}


def caps_of(agent_name: str) -> list[str]:
    return AGENT_CAPABILITIES.get(agent_name, [CAP_READ])
