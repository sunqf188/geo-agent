"""FastAPI 应用入口。启动: python -m uvicorn src.api.main:app"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from .routes import agents, analytics, agency, admin, audit, billing, branding, business, chat, compliance, conversation, distribution, editorial, instructions, ip_region, knowledge, leads, material, media, model_profiles, model_router, models, notify, ops, provenance, publish_account, rbac, r3, review, scheduler, sentiment_alert, site_kg_health, tenant, track, users, webhook
from ..web import router as web_router

from ..core.config import settings

app = FastAPI(
    title="智枢GEO 生成式引擎优化 Agent 智能 SaaS 平台",
    description="1 个编排中枢 + 8 大模块子 Agent（诊断/知识/内容/合规/分发/监测/智能体/系统管理）"
                "+ 多模型接入 + RAG 知识库 + 用户管理体系 + 对话式智能助手",
    version="0.3.0",
)

# ---- G16 轻量限流（slowapi 可选；缺失时自动跳过，路由可通过 @limiter.limit 启用）----
try:
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address
    from starlette.responses import JSONResponse

    _limiter = Limiter(key_func=get_remote_address)
    app.state.limiter = _limiter

    @app.exception_handler(RateLimitExceeded)
    async def _rl_handler(request, exc):  # noqa: ANN001
        return JSONResponse(status_code=429, content={"detail": "请求过于频繁，请稍后重试"})
except Exception:
    _limiter = None
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(business.router)
app.include_router(knowledge.router)
app.include_router(agents.router)
app.include_router(models.router)
app.include_router(rbac.router)
app.include_router(branding.router)
app.include_router(billing.router)
app.include_router(analytics.router)
app.include_router(agency.router)
app.include_router(scheduler.router)
app.include_router(instructions.router)
app.include_router(admin.router)
app.include_router(model_profiles.router)
app.include_router(review.router)
app.include_router(editorial.router)
app.include_router(sentiment_alert.router)
app.include_router(webhook.router)
app.include_router(model_router.router)
app.include_router(provenance.router)
app.include_router(users.router)
app.include_router(track.router)
app.include_router(chat.router)
app.include_router(conversation.router)
app.include_router(leads.router)
app.include_router(publish_account.router)
app.include_router(compliance.router)
app.include_router(distribution.router)
app.include_router(tenant.router)
app.include_router(notify.router)
app.include_router(audit.router)
app.include_router(ops.router)
app.include_router(media.router)
app.include_router(r3.router)
app.include_router(ip_region.router)
app.include_router(material.router)
app.include_router(site_kg_health.router)
app.include_router(site_kg_health.site_router)
app.include_router(site_kg_health.health_router)
app.include_router(web_router)


@app.middleware("http")
async def rate_limit_middleware(request, call_next):
    # P9-A2：仅在生产鉴权开启且限流启用时生效；超频返回 429
    if settings.require_auth and settings.rate_limit_enabled and request.url.path.startswith("/api/v1"):
        from starlette.responses import JSONResponse

        from src.core.ratelimit import limiter as _lim

        # 限流维度：优先按令牌中的租户，否则按客户端 IP
        auth = request.headers.get("Authorization", "")
        key = auth or request.client.host or "anon"
        if not _lim.allow(key):
            return JSONResponse(status_code=429, content={"detail": "请求过于频繁，请稍后重试"})
    return await call_next(request)


@app.on_event("startup")
def _startup() -> None:
    import logging

    from src.core.config import settings
    from src.services import rbac

    logging.getLogger(__name__).info("应用启动完成")
    # 种子初始管理员（Admin / 123456789，首次登录强制改密）
    try:
        rbac.seed_default_admin()
    except Exception as e:  # pragma: no cover
        logging.getLogger(__name__).warning("种子管理员失败: %s", e)
    # P9-C2：写入平台内置合规规则（幂等）
    try:
        from src.services.compliance_rules import seed_system_rules

        seed_system_rules()
    except Exception as e:  # pragma: no cover
        logging.getLogger(__name__).warning("种子合规规则失败: %s", e)
    if settings.scheduler_enabled:
        try:
            from src.core.scheduler import get_scheduler

            get_scheduler().start()
        except Exception as e:  # 调度器启动失败不应拖垮整个应用
            logging.getLogger(__name__).warning("调度器启动失败: %s", e)
    # P8-A：启动指令调度 worker（高优用户指令优先，无指令时才跑自动任务）
    if settings.scheduler_enabled:
        try:
            from src.core.dispatch import get_worker

            get_worker().start()
        except Exception as e:  # worker 启动失败不应拖垮整个应用
            logging.getLogger(__name__).warning("调度 worker 启动失败: %s", e)


@app.on_event("shutdown")
def _shutdown() -> None:
    from src.core.scheduler import get_scheduler

    try:
        get_scheduler().stop()
    except Exception:
        pass
    try:
        from src.core.dispatch import get_worker

        get_worker().stop()
    except Exception:
        pass


_LANDING = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>GEO/AEO 智能体 SAAS 平台</title>
<style>body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;background:#0f1220;color:#e6e8f0;margin:0;display:flex;min-height:100vh;align-items:center;justify-content:center}
.card{background:#1a1f35;padding:40px 48px;border-radius:16px;box-shadow:0 10px 40px rgba(0,0,0,.4);text-align:center;max-width:520px}
h1{margin:0 0 8px;font-size:24px}.sub{color:#9aa3c0;margin-bottom:28px}
a.btn{display:inline-block;margin:8px;padding:12px 22px;border-radius:10px;background:#4f7cff;color:#fff;text-decoration:none;font-weight:600}
a.btn.alt{background:#2a3150}</style></head>
 <body><div class="card"><h1 id="brandH1">维智 GEO/AEO 智能体 SAAS 平台</h1>
 <p class="sub">GEO 生成式引擎优化 · 6 大模块子 Agent · 多模型接入 · 用户管理体系</p>
 <a class="btn" href="/login">登录控制台</a>
 <a class="btn alt" href="/console">指令工作台</a>
 <a class="btn alt" href="/agents">Agent 管理中心</a>
  <a class="btn alt" href="/admin">管理后台</a>
  <a class="btn alt" href="/merchant">商家门户</a>
  <a class="btn alt" href="/ops-dashboard">运营看板</a>
  <a class="btn alt" href="/docs">接口文档 (Swagger)</a>
 <a class="btn alt" href="/healthz">存活探针</a>
 <p class="sub" style="margin-top:24px">默认管理员：Admin / 123456789（首次登录需修改密码）</p>
 </div>
 <script>
 (async function(){
   try{const r=await fetch('/api/v1/branding/by-host');const j=await r.json();const b=j.branding||{};
     if(b.brand_name){document.title=b.brand_name;const h=document.getElementById('brandH1');if(h)h.textContent=b.brand_name;}
   }catch(e){}
 })();
 </script>
 </body></html>"""


@app.get("/", response_class=HTMLResponse, summary="平台落地页")
def root():
    return _LANDING


@app.get("/healthz")
def healthz():
    """容器/隧道存活探针。"""
    return {"status": "ok"}
