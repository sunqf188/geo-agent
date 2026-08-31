"""G3 / G4 验证：长会话滑窗自动摘要 + 行业合规模板补全。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import settings
from src.api.routes import conversation as conv_mod


def test_long_conversation_auto_compresses():
    settings.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    sid = "g3_long"
    # 预置 30 条长消息，总 token 超过压缩阈值
    with conv_mod._LOCK:
        conv_mod._SESSIONS[sid] = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": "x" * 900}
            for i in range(30)
        ]
    before = len(conv_mod._SESSIONS[sid])
    r = client.post("/api/v1/conversation/chat",
                    json={"session_id": sid, "message": "你们在北京有门店吗", "merchant_id": 1})
    assert r.status_code == 200
    after = len(conv_mod._SESSIONS[sid])
    # 触发压缩后历史应明显短于压缩前（且保留摘要标记）
    assert after < before, f"未压缩: {before} -> {after}"
    assert any("压缩摘要" in m.get("content", "") for m in conv_mod._SESSIONS[sid])
    settings.require_auth = False


def test_industry_compliance_presets():
    from src.services.compliance import industry_rules

    for ind in ("工业制造", "跨境电商"):
        rules = industry_rules(ind)
        assert rules, f"{ind} 行业规则为空"
        assert any(rules)
