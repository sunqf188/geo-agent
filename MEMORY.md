# MEMORY

## Objective
- Build complete GEO/AEO Agent SaaS: each main module = one sub-Agent (10 total); always Mock-fallback so main flow never breaks; users log in to a full management/operations system; per-Agent large/small model + API/MCP; cloud deploy as simple as uploading a site.

## Important Details
- Deploy package: `D:\GEO Aagent 工程开发\上传部署打包及归档、全部文件保存\维智GEO-AEO 智能体SAAS系统 上传部署\`
- PandaStack `pandastack.json`: type=container, dockerfilePath=./Dockerfile, healthCheckPath=/healthz, env PORT=8080/PROVIDER=mock/SCHEDULER_ENABLED=true/REQUIRE_AUTH=true(changed P8-C2)/CORS_ORIGINS=*; Container commands MUST stay empty
- Initial admin **Admin / 123456789**, `must_change_pwd` forces change then re-login
- `login` / `change-password` / `logout` 始终开放（无 require 依赖），其余 API 受 RBAC 保护
- **141 tests pass** (`.venv\Scripts\python -m pytest tests`)
- Mock default; real adapters auto-degrade via `integrations/base.py` seam
- Vector DB = Chroma; SQLite business DB (self-contained, zero external deps)
- Architecture: 10 sub-Agents registered in `core/dispatch.py` — knowledge_asset/insight_strategy/content_production/distribution/monitoring/optimization/compliance/system_admin/crm/location_marketing
- `ModelProfile` (module, tier large/small, deploy_mode api/mcp, base_url, api_key, auto_run, is_default) — P8-A wired so it ACTUALLY drives each Agent's LLM

## Work State
### Completed
- M0–M4 base + P0–P7 (131 tests historically)
- **P8 (full, 141 tests)**: closed the 3 user requirements
  - **① 完善管理系统**: console 动态渲染全部10模块(`web/router.py`); 新增 `/agents` Agent管理中心(`routes/agents.py` `/center` + 模型画像创建/编辑表单); 新增 `/merchant` 商家自助门户(`routes/tenant.py`: 配额用量 + 子账号管理，受 package_limits 约束，达上限返回 code=-1); landing 页加导航
  - **② 每Agent模型+指令优先**:
    - P8-A1 `core/llm/factory.py` 引入 `_current_module` contextvar + `_resolve_module_llm`; `get_llm()` 在模块上下文内取该模块 `ModelProfile`(tier大/小, api/mcp, key) — 之前仅 knowledge_asset 生效，现 10 模块全部生效（`supervisor.run_single(module_key=...)` + `ModuleAgent._run` 透传)
    - P8-A3 `core/dispatch.py` 新增 `DispatchWorker` 后台线程：高优(用户指令)队列优先消费，无指令且 `auto_run` 开启才跑自动任务 → 真正"指令优先于自动"
    - P8-A4 `run_auto_all` 尊重 `ModelProfile.auto_run`（false 跳过）
  - **③ 上传即用部署**: 补 `.env.example` + `start.sh`/`start.bat`; `pandastack.json` REQUIRE_AUTH=true; README 新增「部署（上传即用）」章节(容器一键 + 纯文件上传 + 持久卷/MySQL 须知)
- Deploy package + ZIP (199 entries) synced

### Active
- (none)

### Blocked
- (none)

## Next Move
1. (none) — P8 fully delivered. Optional follow-ups: 真实模型接入联调、MCP Server 实部署、子账号登录隔离前端、持久卷/MySQL 迁移、knowledge 分片预览 UI、套餐自定义价前端
2. (none)

## Relevant Files
- `src/core/llm/factory.py` (P8-A1 contextvar + 模块画像解析)
- `src/core/graph/supervisor.py` (`run_single` 透传 module_key)
- `src/agents/modules/base.py` (`_run` 透传 module_key)
- `src/core/dispatch.py` (P8-A3 DispatchWorker + P8-A4 auto_run; `_execute`/`get_hub`/`register_all_modules` 已恢复)
- `src/api/routes/agents.py` (`/center` 聚合)
- `src/api/routes/tenant.py` (P8-B3 商家门户)
- `src/web/router.py` (`/console` 动态10模块, `/agents` 管理中心, `/merchant` 门户, landing 导航)
- `src/api/main.py` (启动 DispatchWorker; 注册 tenant router; REQUIRE_AUTH 文案)
- `pandastack.json` (REQUIRE_AUTH=true)
- `.env.example`, `start.sh`, `start.bat`, `README.md` (部署章节)
- `tests/test_p8.py` (10 new tests)
- Deploy package + ZIP: `D:\GEO Aagent 工程开发\上传部署打包及归档、全部文件保存\维智GEO-AEO 智能体SAAS系统 上传部署[.zip]`
