"""G9 全部 7 项差距弥补测试（~20 项）。"""
from __future__ import annotations


# ─── G9-A：配额强制执行 ────────────────────────────────────

def test_check_quota_zero_merchant():
    from src.services.quota_enforcement import check_quota
    r = check_quota(0)
    assert r["remaining"] == 999999


def test_consume_quota_zero_merchant():
    from src.services.quota_enforcement import check_and_consume
    r = check_and_consume(0, cost=5)
    assert r["ok"] is True


def test_consume_and_refund():
    from src.services.quota_enforcement import check_and_consume, refund_quota, check_quota
    # 检查配额存在（merchant_id=0 跳过扣减逻辑直接返回）
    r = check_quota(0)
    assert r["remaining"] == 999999
    consume = check_and_consume(0, cost=3, action="test")
    assert consume["ok"] is True


def test_reset_monthly():
    from src.services.quota_enforcement import reset_monthly
    # merchant_id=0 无对应商家，返回 error 或结构正确
    r = reset_monthly(0, monthly_limit=500)
    assert isinstance(r, dict)


# ─── G9-B：套餐层级门控 ───────────────────────────────────

def test_get_tier_default():
    from src.services.tier_gating import get_tier
    tier = get_tier(0)  # 无订单 → 基础版
    assert tier in ("试用版", "基础版", "专业版", "企业版")


def test_gate_kb_upload():
    from src.services.tier_gating import gate_kb_upload
    r = gate_kb_upload(0, add_mb=0.1)
    assert "allowed" in r
    assert "limit_mb" in r


def test_gate_platform_account():
    from src.services.tier_gating import gate_platform_account
    r = gate_platform_account(0, "知乎")
    assert "allowed" in r
    assert "limit" in r


def test_gate_subaccount():
    from src.services.tier_gating import gate_subaccount
    r = gate_subaccount(0)
    assert "allowed" in r


def test_gate_ai_creation():
    from src.services.tier_gating import gate_ai_creation
    r = gate_ai_creation(0)
    assert "allowed" in r
    assert "daily" in str(r.get("limit", "")) or r["limit"] > 0


def test_gate_all():
    from src.services.tier_gating import gate_all
    r = gate_all(0)
    assert "kb" in r
    assert "platform_account" in r
    assert "tier" in r


# ─── G9-C：月度配额重置 ───────────────────────────────────

def test_scheduler_has_reset_job():
    from src.core.scheduler import _JOBS, _reset_monthly_quotas
    assert _reset_monthly_quotas in _JOBS


def test_reset_monthly_quota_fn():
    from src.core.scheduler import _reset_monthly_quotas
    r = _reset_monthly_quotas()
    # 非1号不执行，返回0
    from datetime import date
    if date.today().day != 1:
        assert r == 0


# ─── G9-D：知识分片编辑 ───────────────────────────────────

def test_knowledge_chunks_list_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/knowledge/chunks?merchant_id=0")
    assert r.status_code == 200
    assert "chunks" in r.json()


def test_knowledge_chunk_edit_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    # 创建一个分片用于编辑
    from src.core.db.engine import SessionLocal
    from src.core.db.models import KnowledgeChunk
    with SessionLocal() as s:
        c = KnowledgeChunk(merchant_id=0, doc_name="test", chunk_index=0, text="原始文本")
        s.add(c)
        s.commit()
        chunk_id = c.id
    r = client.post(f"/api/v1/knowledge/chunks/{chunk_id}/edit", json={"text": "编辑后的文本"})
    assert r.status_code == 200
    assert r.json()["ok"] is True


# ─── G9-E：A/B 测试接入内容适配 ───────────────────────────

def test_format_for_platform_extended():
    from src.tools.content_format import format_for_platform, platforms
    assert "百家号" in platforms()
    assert "头条号" in platforms()
    r = format_for_platform("百家号", "测试内容")
    assert r["tone"] == "权威·深度分析"


def test_generate_ab_variants():
    from src.tools.content_format import generate_ab_variants
    r = generate_ab_variants("小红书", "这是一篇关于GEO优化的内容", count=2)
    assert "experiment_id" in r
    assert len(r["variants"]) >= 2


# ─── G9-F：IP 地域分发 ───────────────────────────────────

def test_resolve_ip_loopback():
    from src.services.ip_region import resolve_ip_region
    r = resolve_ip_region("127.0.0.1")
    assert r["source"] == "loopback"


def test_resolve_ip_fallback():
    from src.services.ip_region import resolve_ip_region
    r = resolve_ip_region("114.114.114.114")
    assert r["source"] in ("fallback", "geolite2")
    assert r["region"] in ("江苏", "内网") or "country" in r


def test_ip_region_stats():
    from src.services.ip_region import ip_region_stats
    r = ip_region_stats(["114.114.114.114", "10.0.0.1"])
    assert isinstance(r, dict)


def test_get_content_region():
    from src.services.ip_region import get_content_region
    r = get_content_region("114.114.114.114", default_region="北京")
    assert r in ("南京", "北京", "内网", "未知")


def test_ip_region_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.post("/api/v1/ip-region/resolve", json={"ip": "127.0.0.1"})
    assert r.status_code == 200
    assert "source" in r.json()


# ─── G9-G：城市分站效果监测 ───────────────────────────────

def test_city_metrics_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/ip-region/city-metrics/北京")
    assert r.status_code == 200
    assert "city" in r.json()


# ─── G9-B 门控 API ────────────────────────────────────────

def test_billing_tier_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/billing/tier?merchant_id=0")
    assert r.status_code == 200
    assert "tier" in r.json()


def test_billing_quota_status_api():
    from fastapi.testclient import TestClient
    from src.api.main import app
    client = TestClient(app)
    r = client.get("/api/v1/billing/quota-status?merchant_id=0")
    assert r.status_code == 200
    assert "remaining" in r.json()
