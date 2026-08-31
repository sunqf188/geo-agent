"""模型画像（P2/T2.1）：描述「某模块使用哪个模型、大/小模型、API/本地/MCP、预算、是否自动执行」。

结构保持轻量，可由配置/数据库持久化（见 core.db.models.ModelProfile）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ModelProfile:
    provider: str = "mock"
    model: str = ""
    tier: str = "large"            # large | small
    deploy_mode: str = "api"       # api | local | mcp | edge
    base_url: str = ""
    api_key: str = ""
    token_budget: int = 0          # 0 表示不限制
    auto_run: bool = True
    module: str = ""               # 绑定模块 key；空表示默认画像
    name: str = ""
    role: str = "reasoning"        # reasoning/embedding/classification/cleaning/validation
    status: str = "active"         # active/testing/disabled
    edge: bool = False             # 端侧/私有化部署
    quantization: str = "none"     # none/int8

    def to_dict(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "tier": self.tier,
            "deploy_mode": self.deploy_mode,
            "base_url": self.base_url,
            "api_key": self.api_key,
            "token_budget": self.token_budget,
            "auto_run": self.auto_run,
            "module": self.module,
            "name": self.name,
            "role": self.role,
            "status": self.status,
            "edge": self.edge,
            "quantization": self.quantization,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ModelProfile":
        return cls(
            provider=d.get("provider", "mock"),
            model=d.get("model", ""),
            tier=d.get("tier", "large"),
            deploy_mode=d.get("deploy_mode", "api"),
            base_url=d.get("base_url", ""),
            api_key=d.get("api_key", ""),
            token_budget=int(d.get("token_budget", 0) or 0),
            auto_run=bool(d.get("auto_run", True)),
            module=d.get("module", ""),
            name=d.get("name", ""),
            role=d.get("role", "reasoning"),
            status=d.get("status", "active"),
            edge=bool(d.get("edge", False)),
            quantization=d.get("quantization", "none"),
        )

    @classmethod
    def default(cls) -> "ModelProfile":
        from ..config import settings

        return cls(provider=settings.provider.value if hasattr(settings.provider, "value") else str(settings.provider))
