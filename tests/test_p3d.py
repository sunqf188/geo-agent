"""P3-D / 白皮书「业务承接闭环」验证：会话→线索→业务资产（数字员工/AI落地页/会议/方案）API 与业务承接模块。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.core.config import settings
from src.agents.modules.business_conversion import BusinessConversionModule, grade_from_message
from src.core.dispatch import get_hub


def test_module_registered():
    hub = get_hub()
    assert "business_conversion" in hub.modules
    assert "convert" in hub.modules["business_conversion"].action_map


def test_grade_from_message():
    lvl, contact = grade_from_message("我想合作，电话 13800138000")
    assert contact == "13800138000"
    assert lvl in ("mid", "high")
    lvl2, _ = grade_from_message("随便看看你们做什么")
    assert lvl2 == "low"


def test_convert_produces_lead_and_assets():
    from src.memory.store import set_business

    set_business({"name": "测试品牌", "industry": "本地生活", "city": "北京", "merchant_id": 7})
    mod = BusinessConversionModule()
    out = mod.run_instruction({
        "action": "convert",
        "payload": {"message": "想合作，微信 geo_partner_01", "merchant_id": 7, "source": "测试"},
    })
    res = out["result"]
    assert res["contact"] == "geo_partner_01"
    assert res["lead_id"] is not None
    assert "digital_employee" in res["recommendations"]
    assert "ai_site" in res["assets"]


def test_conversation_chat_api():
    settings.require_auth = False
    app = __import__("src.api.main", fromlist=["app"]).app
    client = TestClient(app)
    r = client.post("/api/v1/conversation/chat",
                    json={"message": "你们在北京有门店吗？电话 13900139000", "merchant_id": 1})
    assert r.status_code == 200
    j = r.json()
    assert j["contact"] == "13900139000"
    assert j["lead_id"]
    assert j["reply"]
    assert j["recommendations"]
    settings.require_auth = False
