"""MCP 适配器（零依赖占位）测试。"""
from __future__ import annotations

from src.mcp.client import MCPClient, get_rag_retriever, get_tracker
from src.mcp.server import MockMCPServer, build_server


def test_server_is_mock_without_mcp_dep():
    srv = build_server()
    assert isinstance(srv, MockMCPServer)
    assert any(t["name"] == "geo_diagnostic" for t in srv.list_tools())


def test_client_raises_without_mcp():
    c = MCPClient("http://fake")
    try:
        c.call("x", {})
        assert False, "应抛出 NotImplementedError"
    except NotImplementedError:
        pass


def test_rag_retriever_falls_back_internally():
    retr = get_rag_retriever()
    # 未配置外部 MCP 时应回退为内部检索对象（统一 .retrieve() 接口）
    assert hasattr(retr, "retrieve")
    assert isinstance(retr.retrieve("测试查询"), list)


def test_tracker_none_without_mcp():
    tracker = get_tracker()
    # 未配置外部 MCP 时返回安全空追踪器（统一 .track() 接口，不再为 None）
    assert hasattr(tracker, "track")
    assert tracker.track("品牌", "好吗") == []
