"""P1-C 验证：本地/边缘推理连接器（Ollama/llama.cpp/vLLM 兼容端点）+ factory 路由 + Mock 降级。"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.core.config import ModelProvider
from src.core.llm.factory import get_llm
from src.core.llm.local import LocalLLM
from src.core.llm.mock import MockLLM


def _fake_resp(payload):
    r = MagicMock()
    r.raise_for_status.return_value = None
    r.json.return_value = payload
    return r


def test_local_llm_chat_and_embed():
    chat = _fake_resp({"choices": [{"message": {"content": "本地回复"}}]})
    emb = _fake_resp({"data": [{"embedding": [0.1, 0.2, 0.3]}]})
    with patch("requests.post", side_effect=[chat, emb, emb]):
        llm = LocalLLM(model="qwen2.5:7b", base_url="http://localhost:11434/v1")
        assert llm.chat("sys", "hello") == "本地回复"
        vecs = llm.embed(["a", "b"])
        assert len(vecs) == 2 and vecs[0] == [0.1, 0.2, 0.3]


def test_factory_routes_local_provider():
    chat = _fake_resp({"choices": [{"message": {"content": "ok"}}]})
    emb = _fake_resp({"data": [{"embedding": [0.0]}]})
    with patch("requests.post", side_effect=[chat, emb]):
        llm = get_llm(provider=ModelProvider.LOCAL, deploy_mode="local", model="x")
        # P2-B：默认开启语义缓存时工厂会套一层 CachingLLM，底层仍为 LocalLLM
        inner = llm.inner if hasattr(llm, "inner") else llm
        assert isinstance(inner, LocalLLM)


def test_factory_local_falls_back_to_mock_on_error():
    with patch("requests.post", side_effect=RuntimeError("connection refused")):
        # 端点不可达时，LocalLLM 在调用层回落 Mock，不抛异常、返回可用结果
        llm = get_llm(provider=ModelProvider.LOCAL, deploy_mode="edge", model="x")
        inner = llm.inner if hasattr(llm, "inner") else llm
        assert isinstance(inner, LocalLLM)
        assert isinstance(llm.chat("sys", "hi"), str)
        assert isinstance(llm.embed(["a"])[0][0], float)


def test_local_in_available_providers():
    from src.core.llm.factory import available_providers

    assert "local" in available_providers()
