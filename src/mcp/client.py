"""MCP Client 适配器（零依赖占位 + 真实接入 seam）。

提供统一接口消费外部 MCP 服务（如外部 RAG / GEO 追踪服务）。
- 配置了 MCP_RAG_URL / MCP_TRACKER_URL 时，由外部 MCP 服务接管对应能力；
- 未配置或未安装 `mcp` 时，回退到平台内部实现。
"""
from __future__ import annotations

from typing import List

try:
    from mcp import ClientSession  # type: ignore

    _HAS_MCP = True
except Exception:  # pragma: no cover - 依赖可选
    _HAS_MCP = False

from src.core.config import settings
from src.core.llm.base import BaseLLM


class MCPClient:
    """最小 MCP 客户端封装；真实会话逻辑在 _HAS_MCP 时启用。"""

    def __init__(self, url: str):
        self.url = url

    def call(self, method: str, params: dict) -> dict:
        if not _HAS_MCP:
            raise NotImplementedError(
                f"未安装 mcp 包，无法接入外部 MCP 服务 {self.url}；`pip install '.[mcp]'` 后启用"
            )
        # 真实实现：建立 ClientSession(self.url) 并调用 session.call_tool(...)
        raise NotImplementedError("真实 MCP 会话接入待补充")


class MCPBackedRetriever:
    """由外部 MCP 服务提供的 RAG 检索（占位，接口与内部 retriever 一致）。"""

    def __init__(self, url: str):
        self._client = MCPClient(url)

    def retrieve(self, query: str, top_k: int = 4) -> List[dict]:
        return self._client.call("retrieve", {"query": query, "top_k": top_k})


class LocalRetriever:
    """未启用外部 MCP 时的内部检索封装（统一 .retrieve() 接口）。"""

    def retrieve(self, query: str, top_k: int = 4) -> List[dict]:
        from src.core.rag.retriever import retrieve

        return retrieve(query, top_k=top_k)


class MCPBackedTracker:
    """由外部 MCP 服务提供的 GEO 追踪（占位）。"""

    def __init__(self, url: str):
        self._client = MCPClient(url)

    def track(self, brand: str, question: str) -> list:
        return self._client.call("geo_track", {"brand": brand, "question": question})


class NullTracker:
    """未启用外部 MCP 时的空追踪器（统一 .track() 接口，避免调用方 AttributeError）。"""

    def track(self, brand: str, question: str) -> list:
        return []


def get_rag_retriever():
    """返回当前生效的 RAG 检索器：外部 MCP 优先，否则内部实现（契约统一为 .retrieve()）。"""
    if settings.mcp_enabled and settings.mcp_rag_url:
        return MCPBackedRetriever(settings.mcp_rag_url)
    return LocalRetriever()


def get_tracker():
    """返回当前生效的 GEO 追踪器：外部 MCP 优先，否则空追踪器（契约统一为 .track()）。"""
    if settings.mcp_enabled and settings.mcp_tracker_url:
        return MCPBackedTracker(settings.mcp_tracker_url)
    return NullTracker()


class MCPBackedLLM(BaseLLM):
    """由外部 MCP 服务提供的模型算力（OpenAI 兼容 over MCP）。

    部署模式 deploy_mode='mcp' 时由工厂路由到此；未安装 `mcp` 或未接入会话时降级为 Mock。
    """

    def __init__(self, url: str = "", model: str = "mcp-model"):
        super().__init__(model=model, base_url=url)
        self.url = url

    def chat(self, system: str, user: str, temperature: float = 0.7, task: str = "") -> str:
        if not _HAS_MCP:
            raise NotImplementedError(
                f"未安装 mcp 包，无法接入外部 MCP 模型算力 {self.url}；`pip install '.[mcp]'` 后启用"
            )
        raise NotImplementedError("MCP-backed LLM 会话接入待补充")

    def embed(self, texts: list) -> list:
        if not _HAS_MCP:
            raise NotImplementedError("未安装 mcp 包，无法接入外部 MCP 模型算力")
        raise NotImplementedError("MCP-backed 向量化接入待补充")
