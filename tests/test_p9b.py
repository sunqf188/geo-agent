"""P9-B 验证：B 类外部真实集成（代理池 / 地图 API / RAGFlow 文档解析 / 真实渠道发布 / Milvus）。

全部用例均在不配置真实 Key 的 Mock 模式下运行，验证「真实优先、失败/缺配置自动降级」不中断主流程；
真实分支的连通性由部署环境配置 Key 后生效（此处不发起真实网络请求）。
"""
from __future__ import annotations

import os
import tempfile
import textwrap

import pytest

from src.core.config import settings, VectorStoreType
from src.integrations.proxy import ProxyPool
from src.integrations.publish import MediaPublisher, _CONNECTORS
from src.integrations.docparse import RAGFlowParser, parse_document
from src.tools import geo_tool


@pytest.fixture(autouse=True)
def _no_real_keys(monkeypatch):
    for k in ("PROXY_POOL_URL", "PROXY_API_URL", "AMAP_API_KEY", "MAP_API_KEY",
              "RAGFLOW_API_KEY", "MEDIA_API_URL"):
        monkeypatch.delenv(k, raising=False)
    yield


# ---------------- B1 代理池 ----------------
def test_proxy_pool_degrades_to_direct():
    assert ProxyPool().get() is None
    assert ProxyPool().proxies() == {}


# ---------------- B2 地图 API ----------------
def test_geo_analyze_mock_when_provider_mock():
    settings.provider = VectorStoreType.CHROMA  # 确保非 mock 干扰？仅 map
    from src.core.config import ModelProvider

    settings.provider = ModelProvider.MOCK
    r = geo_tool.geo_analyze("杭州")
    assert r["business_districts"]
    assert r.get("real") is not True


def test_ip_to_city_mock_without_key():
    r = geo_tool.ip_to_city("8.8.8.8")
    assert r["real"] is False and r["city"]


# ---------------- B3 RAGFlow 文档解析 ----------------
def test_ragflow_parser_falls_back_to_local():
    assert RAGFlowParser()._real_configured() is False
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(textwrap.dedent("""\
            GEO 是生成式引擎优化。商家需要结构化知识库。
            本地生活服务正在被 AI 搜索重塑。"""))
        path = f.name
    try:
        docs = parse_document(path)
        assert docs and all("text" in d for d in docs)
    finally:
        os.unlink(path)


# ---------------- B4 真实渠道发布 ----------------
def test_media_publisher_mock_without_connector():
    assert MediaPublisher()._real_configured() is False
    out = MediaPublisher().publish({"title": "t", "body": "b"}, platforms=["小红书", "抖音"])
    assert out["mock"] is True and out["published_to"]


def test_builtin_platform_connectors_registered():
    for p in ("抖音", "小红书", "知乎", "视频号", "微信公众号", "官网博客"):
        assert p in _CONNECTORS


# ---------------- B5 Milvus 向量库（缺依赖自动回退 Chroma） ----------------
def test_vectorstore_milvus_degrades_to_chroma():
    prev = settings.vector_store
    settings.vector_store = VectorStoreType.MILVUS
    try:
        from src.core.rag.vectorstore import VectorStore

        vs = VectorStore(collection="test_p9b", merchant_id=1)
        # 无 pymilvus 时应回退到 chroma，可正常增删查
        assert vs._kind == "chroma"
        n = vs.add_documents([{"text": "知识库样例", "metadata": {"source": "t"}}])
        assert n == 1
        assert vs.search("知识库")
    finally:
        settings.vector_store = prev
