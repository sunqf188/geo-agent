# AI-GEO 全域智能营销 SaaS 平台（Agent 智能架构版）

[![Deploy to PandaStack](https://dashboard.pandastack.io/deploy)](https://dashboard.pandastack.io/deploy?repo=<你的GitHub用户名>/<仓库名>)

> 一键部署：把仓库推到 GitHub 公开库后，点上面按钮即自动读取根目录 `pandastack.json` 部署（容器模式，端口 8080，健康检查 `/healthz`）。详见 `PANDASTACK部署手册.md`。
> ⚠️ PandaStack 免费层 15 分钟休眠且节点在海外，仅适合海外演示；国内常驻见 `DEPLOY.md` 方案 D。

> 对标 **云罗GEO · 品达GEO · 旗引GEO**，融合大模型 Agent，落地 **GEO + AEO + AIO 一体化** 的
> 面向「企业/本地商家 + 城市代理商」的全域智能营销 SaaS。
> 架构采用 **每个主功能模块 = 一个子 Agent（混合架构）**：AI 自主型模块封装为 13 个子 Agent 接入编排中枢；
> 事务型模块（权限/贴牌/分账/案例/培训）作为基础服务 + 工具，由 Agent 调用。
> **默认 Mock 模式，零 API Key 即可端到端运行**；配置真实 Key / 地图 / 平台端点后自动切换。

---

## 一、整体架构（混合架构）

```
┌──────────────────────────────────────────────────────────────────────┐
│                  编排中枢 Supervisor (LangGraph)                       │
│   两种图：核心5环流水线 / 11步全业务闭环；支持单 Agent 按需调度          │
└───┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┬────┘
    │    │    │    │    │    │    │    │    │    │    │    │    │
 ①关键词 ②内容 ③多模态 ④GEO ⑤AEO ⑥地理 ⑦分发 ⑧客服 ⑨AIO ⑩归因 ⑪投放 ⑫复盘 ⑬招商
   （13 个子 Agent，统一接口 run(state: GeoState)->GeoState）
        │
        ├── 共享底座①：LLM 多模型网关（mock/豆包/通义/DeepSeek/Kimi + 缺Key降级）
        ├── 共享底座②：RAG 知识库引擎（加载/分块/向量化/引用溯源）
        └── 基础服务层：RBAC / OEM贴牌 / 分账计费 / 合规风控 / 通知 / 看板 / A-B / 告警 / 代理商

持久化：SQLite（业务/RAG元数据/多租户字段）+ Chroma（向量库），轻量可平滑升级 MySQL+Mongo。
```

---

## 二、模块 → 实现 映射（文档 28 项全覆盖）

| 文档模块 | 功能 | 实现位置 |
|---|---|---|
| **M1 多租户中台** | 四级RBAC权限 | `services/rbac.py` + `routes/rbac.py` + `deps.py`(鉴权依赖) |
| | OEM贴牌定制 | `services/branding.py` + `routes/branding.py` |
| | 套餐分账计费 | `services/billing.py`(套餐/订单/佣金/配额) + `routes/billing.py` |
| | 消息通知+合规风控 | `services/notification.py` + `services/compliance.py`（敏感词+脱敏，已接入内容生成Agent） |
| | 多端适配 | 后端 REST API 天然多端（前端另立 Vue3 项目） |
| **M2 算力引擎** | 多模型接入 | `core/llm/`（网关+工厂+4供应商+Mock降级） |
| | RAG私有知识库 | `core/rag/`（loader/vectorstore/retriever） |
| | 5大Agent(挖词/内容/投放/客服/复盘) | `agents/keyword|content|delivery|customer|review_agent.py` |
| | 多模态生成 | `agents/multimodal_generation_agent.py` + `tools/multimodal_tool.py`（图文/视频/配音） |
| **M3 GEO/AEO/AIO** | GEO生成式优化 | `agents/geo_optimization_agent.py`（llms.txt + 提及监测 + 站点建议） |
| | AEO答案引擎优化 | `agents/aeo_optimization_agent.py`（问答样本库 + 竞品监控 + 差异化） |
| | AIO智能交互优化 | `agents/aio_interaction_agent.py`（画像分层 + 私域引流） |
| **M4 地理营销** | 全域精准营销 | `agents/geo_marketing_agent.py` + `tools/geo_tool.py`（地图API占位/商圈/人群） |
| **M5 全渠道分发** | 内容分发运营 | `agents/content_distribution_agent.py` + `tools/channel_tool.py`（发布/排期/风控预检） |
| **M6 数据运营** | 实时数据看板 | `services/dashboard.py` + `routes/analytics.py(/dashboard)` |
| | ROI智能归因 | `agents/attribution_agent.py`（多渠归因 + 预算建议 + 告警触发） |
| | A/B智能测试 | `services/ab_test.py` + `routes/analytics.py(/ab/*)` |
| | 智能告警中心 | `services/alert.py`（阈值监控 + 通知） |
| **M7 商业赋能** | 代理商客户管理 | `services/agency.py` + `routes/agency.py` |
| | AI招商物料工具包 | `agents/agency_material_agent.py`（方案/建议书/PPT大纲） |
| | 成功案例库 | `services/agency.py(case)` + `routes/agency.py(/cases)` |
| | 区域保护&总部管控 | `services/agency.py(region_allowed)`（城市独占校验） |
| | 培训学习中心 | `services/agency.py(course)` + `routes/agency.py(/courses)` |

---

## 三、13 个子 Agent

`keyword_mining` `content_generation` `multimodal_generation` `geo_optimization`
`aeo_optimization` `geo_marketing` `content_distribution` `customer_service`
`aio_interaction` `attribution` `delivery_optimization` `effect_review` `agency_material`

统一接口：`class BaseAgent: def run(self, state: GeoState) -> GeoState`。

---

## 四、快速开始

```bash
cd "D:\GEO Aagent 工程开发"
.\.venv\Scripts\python.exe -m venv .venv && .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cp .env.example .env        # 默认 PROVIDER=mock，零 Key 可跑
.\.venv\Scripts\python.exe -m src.api.main     # http://127.0.0.1:8000/docs
.\.venv\Scripts\python.exe -m pytest -q         # 10 项测试全过
```

### 模式说明（agents/run）
- `mode:"pipeline"`  —— 核心 5 Agent 闭环
- `mode:"full_loop"` —— **文档 11 步全业务闭环**（资料→RAG→关键词→内容→多模态→GEO→AEO→地理→分发→客服→AIO→ROI归因/告警→复盘→招商物料）
- `mode:"single"` + `agent:<name>` —— 单 Agent 按需调度

### curl 示例（全闭环）
```bash
curl -X POST http://127.0.0.1:8000/api/v1/business/profile -H "Content-Type: application/json" \
  -d '{"name":"杭州XX门店","industry":"本地生活","city":"杭州","geo_scope":"西湖区"}'
curl -X POST http://127.0.0.1:8000/api/v1/agents/run -H "Content-Type: application/json" \
  -d '{"mode":"full_loop"}'
```

---

## 五、部署（上传即用的云端部署）

平台为**自包含单包**：SQLite（业务/多租户）+ Chroma（向量）均落本地文件，无外部中间件依赖。上传整个工程目录即可运行，复杂度与"上传一个网站"同级。

### 方式 A：容器/一键平台（推荐）
1. 将仓库推到 GitHub 公开库；
2. 点击 README 顶部「Deploy to PandaStack」按钮，平台自动读取根目录 `pandastack.json`（容器模式、端口 8080、健康检查 `/healthz`）构建启动；
3. 启动后访问域名即可登录（默认管理员 `Admin / 123456789`，首次强制改密）。

### 方式 B：纯文件上传（任意云主机/虚拟主机）
1. 把**整个工程目录**上传到服务器（如 `/opt/geo-agent`）；
2. 复制环境模板：`cp .env.example .env`（按需改 `PROVIDER`/`SECRET_KEY`/`REQUIRE_AUTH`）；
3. 运行启动脚本：
   - Linux：`bash start.sh`
   - Windows：`start.bat`
   脚本会自动 `pip install` → `migrate.py` 建库 → `uvicorn` 起服务；
4. 浏览器打开 `http://<服务器IP>:8080` 登录使用。

### 生产必读
- **鉴权**：部署环境 `REQUIRE_AUTH=true`（已写入 `pandastack.json`），所有 API 需登录令牌；`/api/v1/auth/login`、`/change-password` 永久开放以便登录与改密。
- **数据安全**：SQLite + `.chroma` 位于 `data/` 与 `.chroma/`，云主机临时磁盘重启会清空 —— 生产请**挂载持久卷**或改用 MySQL（`models.py` 已预留 `tenant_id`，可平滑迁移）。
- **模型接入**：默认 `mock` 零 Key 可跑；配置真实 `PROVIDER` 与 Key 后，各 Agent 可在「Agent 管理中心」独立选择**大模型/小模型**与 **API / MCP** 部署（缺 Key/依赖自动降级 Mock）。

## 六、扩展指引
- **新增子 Agent**：继承 `agents/base_agent.py` 实现 `run(state)`，在 `core/graph/supervisor.py` 注册即可被 `single` / 加入 `build_full_loop_graph()`。
- **接真实大模型**：`.env` 设 `PROVIDER=deepseek` 并填 Key（工厂缺 Key 自动降级 Mock）。
- **接真实地图/平台/多模态**：替换 `tools/geo_tool.py`、`tools/channel_tool.py`、`tools/multimodal_tool.py` 中的 Mock 分支。
- **持久化升级**：`core/db/models.py` 已预留 `tenant_id` 多租户字段，可平滑迁移至 MySQL + MongoDB + 向量库并启用行级隔离。
- **前端**：后端仅提供 OpenAPI，Vue3 多端后台可独立对接。

---

## 七、参考架构能力对照（吸收 OpenCode 参考工作流）

参考「OpenCode 原生 GEO Agent 工作流」文档，平台已补齐其代表的工程化能力（全部以**适配器+占位**实现，零外部依赖可跑）：

| 参考概念 | 平台实现 | 位置 |
|---|---|---|
| 自定义工具框架（tool/execute 注册） | 统一工具注册表 + 能力门禁 | `tools/registry.py` + `routes` 可经 `call_tool` 调用 |
| Agent 能力分级（researcher/writer/monitor） | 能力矩阵 + BaseAgent.capabilities | `agents/capabilities.py` |
| GEO 诊断分析工具（友好度评分） | FAQ/引用/标题/结构评分 | `tools/geo_diagnostic.py`（已接入内容生成与 GEO 优化 Agent） |
| 内容质量门禁 + 自纠闭环（验证/返工） | 生成后诊断，<70 分带建议重写（最多2轮） | `agents/content_generation_agent.py` + `GeoState.quality_gate` |
| 真实 AI 搜索监测（WebFetch/Playwright） | `AIQueryAdapter`：Mock + Playwright 占位 | `tools/search_tool.py`（排名落库 `brand_mentions` 带 engine/question） |
| MCP 接入（RAG/追踪即插即用） | MCP Server/Client 适配器，零依赖占位 | `mcp/server.py`、`mcp/client.py`（`.env` 配 `MCP_RAG_URL`/`MCP_TRACKER_URL`） |
| 调度/常驻运行（24h 自动团队） | 轻量进程内调度：监测/周报/告警 | `core/scheduler.py` + `routes/scheduler.py`（`SCHEDULER_ENABLED`） |
| 工程化规范（AGENTS.md） | 项目编码/执行规范 | `AGENTS.md` |

### 质量门禁示例
```bash
curl -X POST http://127.0.0.1:8000/api/v1/agents/run -H "Content-Type: application/json" \
  -d '{"mode":"single","agent":"content_generation"}'
# 返回中 quality_gate.score / passed / iterations 即诊断与自纠结果
```

### 调度器
```bash
curl -X POST http://127.0.0.1:8000/api/v1/scheduler/run-once   # 立即跑一轮监测/周报/告警
curl -X POST http://127.0.0.1:8000/api/v1/scheduler/start      # 启动周期任务（需 SCHEDULER_ENABLED 或手动）
```

### MCP（可选）
```bash
pip install ".[mcp]"          # 安装真实 mcp 依赖
# 配置 .env: MCP_ENABLED=true, MCP_RAG_URL=..., MCP_TRACKER_URL=...
python -m src.mcp.server       # 启动 MCP Server 暴露平台能力（需 mcp 依赖）
```

所有外部调用均通过适配器 + `.env` 配置接入；无 Key / 无浏览器 / 无 mcp 时自动降级 Mock，保证零配置可运行。
