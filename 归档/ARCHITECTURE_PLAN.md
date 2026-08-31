# 维智 GEO/AEO 智能体 SaaS 平台 — 全方位优化重构可行性方案（架构规划）

> 规划文档（已批准实施）。覆盖三项总思路：① 可登录的全面 GEO 用户/操作管理系统；② 每模块=专属 Agent，可选大/小模型（API/MCP），用户指令优先于自动任务；③ 云端"上传即运行"极简部署。

## 0. 深度分析 / 检测 / 对比结论

**已具备（强项，可复用）**
- 13 个功能 Agent + LangGraph 两级编排（`pipeline` 5 节点 / `full_loop` 11 节点），`Orchestrator` 调度中枢已存在（`run_single/run_pipeline/run_full_loop`）。
- 鉴权 RBAC（HMAC+pbkdf2、`require_auth` 开关）、多租户 `tenant_id`、进程内 `Scheduler`、A-B/告警/看板、代理商/OEM/计费路由。
- 35 项 pytest 通过，作为回归基线。

**经检测确认的缺口（对比白皮书 17 功能 + 外部集成）**
- 知识图谱/实体识别/一致性校验：缺失；仅 Chroma 向量库。
- 真实 AI 平台监测（提及率/首位推荐率）、竞品真实采集、内容质量校验、爆文采集洗稿、城市分站：缺失或仅为 mock。
- 自媒体 12+ 平台真实发布、WordPress/OAuth、地图/本地生活、CRM/ERP、爬虫集群：缺失。
- 模型工厂仅 `mock/doubao/qwen/deepseek/kimi` 4 种真实供应商；无大/小模型分层、无文心/智谱/元宝、无 MCP 模型路由、无"用户指令优先"任务队列。
- 用户体系仅有登录+角色，无注册/用户管理/操作控制台（指令下发工作台）。
- 部署仅有 Dockerfile + Cloudflare Tunnel 方案，无"上传文件包即运行"的一键机制。

## 1. 三项总思路 → 设计目标

| 目标 | 设计落点 |
|---|---|
| ① 用户可登录的全面 GEO 用户/操作管理系统 | 用户注册/登录/角色/租户 + 操作控制台（按 6 模块下发指令/任务）+ 管理后台（用户/配额/审计） |
| ② 每模块=专属 Agent，可选大/小模型（API/MCP），用户指令优先于自动任务 | 6 个模块子 Agent + 每 Agent 绑定 `ModelProfile`（large/small、api/local、token 预算、auto_run）+ 每 Agent 内"用户指令高优队列 → 自动任务队列" |
| ③ 云端"上传即运行"极简部署 | 自包含部署包（源码+Dockerfile+`start.sh`+`.env` 模板）+ 一键启动 + 零配置 mock 开箱即用 |

## 2. 总体架构（修订版）

```
[用户浏览器] → 登录/操作控制台(类后台管理)
        │
[用户与租户管理层] 注册/登录/RBAC/配额/审计
        │
[指令调度中枢] 接收指令 → 建 Task → 按优先级入 Agent 队列
        │
[6 模块子 Agent]  KnowledgeAsset / InsightStrategy / ContentProduction
                  Distribution / Monitoring / Optimization
        │  decompose
[13 功能 Agent + 工具]  （现状资产，保持不变）
        │
[模型路由层]  ModelProfile{ tier:large|small, deploy:api|local, base_url, token_budget, auto_run }
        ├── 大模型 API（deepseek/qwen-plus/doubao-pro/文心/智谱/元宝）
        ├── 小模型 API（qwen-turbo 等）或 本地 Ollama（可选本地化部署）
        └── 经 MCP server 暴露的模型算力（openai-compatible over MCP）
        │
[外部集成]  AI平台探测 / 自媒体OAuth / 地图 / CRM / 爬虫集群
```

**关键机制（目标②核心）**：每个模块 Agent 维护两条队列——`priority_queue`（用户明确指令，最高优先）与 `auto_queue`（调度器周期/触发任务）。Agent 空闲时先清空 priority_queue，再执行 auto_queue；用户指令到达立即插队优先执行，完成后回到自动任务。

## 3. 目标①：用户/操作管理系统设计
- **用户模型**：`User`（注册/登录/密码pbkdf2/角色）、`Tenant`（多租户）、`Role/Permission`（复用现有 RBAC，增强用户管理 API）。
- **新增 API（`/api/v1/admin`、`/api/v1/console`）**：用户注册/列表/禁用/角色；`GET /console`（6 模块卡片 + 指令模板）、`POST /instructions/submit`（下发指令）、`GET /instructions/{id}`（状态/结果/日志）；套餐/配额（已有 billing）、OEM 贴牌（已有 branding）、指令审计。
- **操作控制台形态**：Admin API + 极简控制台页（非 SPA，可选 Jinja2），把每个模块 Agent 暴露为"可下发指令的工作台"。
- **安全**：`require_auth=true` 生产默认开启；指令级权限校验 + 配额扣减。

## 4. 目标②：模块 Agent + 模型路由 + 指令优先级
- **6 模块子 Agent**（承接白皮书 6 大模块，映射 17 功能）：
  1. 品牌知识资产 → F1、F2
  2. 智能洞察与策略 → F3、F4、F5
  3. 内容生产与优化 → F6、F7、F8、F9
  4. 多渠道分发 → F10、F11、F12
  5. 监测与效果追踪 → F13、F14、F15
  6. 闭环优化 → F16、F17
- **ModelProfile**：`provider, model, tier(large|small), deploy_mode(api|local), base_url, token_budget, auto_run`。大模型=云端强模型 API；小模型=轻量 API（默认）或本地 Ollama（可选本地化部署，不做强制）。调用路径：API 直连 或 经 MCP（模型算力由 MCP server 暴露，factory 支持 `mcp` 路由）。密钥仅存环境变量/密钥库。
- **指令优先级**：用户指令（高优）→ 执行完 → 恢复自动任务。
- **供应商适配**：新增 文心/智谱/元宝 适配器（Adapter + 统一网关），支持用户自备 Key 直连。

## 5. 目标③：极简云端"上传即运行"部署
- **自包含部署包**：源码（src/tests/scripts）+ `pyproject.toml` + `Dockerfile` + `start.sh`/`start.bat` + `.env.example` + 依赖锁 + 健康检查。
- **两种落地**：① VPS/云主机：传包 → `bash start.sh`（或 systemd/nginx）→ 打开面板即完整可用；② 容器 PaaS / Cloudflare Containers(Paid)：检测 Dockerfile 自动构建运行；数据用卷挂载（R2/D1/Postgres 可选）。
- **零配置**：不填 Key → Mock 模式全功能可演示；填 Key 即接真实模型；`REQUIRE_AUTH`/`SECRET_KEY`/`CORS_ORIGINS` 一键配置。

## 6. 实施路线图（已批准执行）

- **P0 基础闭环补齐**：知识图谱/实体识别/一致性(F1/F2)、三维度诊断(F5)、竞品真实监测(F14)、内容质检(F17)。
- **P1 模块子 Agent 编排层 + 指令调度中枢 + 优先级队列**（目标②骨架）。
- **P2 模型路由工厂 + 大/小模型 + MCP 接入 + 文心/智谱/元宝适配**（目标②算力）。
- **P3 用户/操作管理系统**：注册/登录/用户管理/控制台/审计（目标①）。
- **P4 极简部署包 + 一键脚本 + 健康检查 + 持久化**（目标③）。
- **P5 外部集成**：爬虫监测/自媒体 OAuth/地图/CRM + 闭环飞轮(F3/F4/F13/F15/F16)。

### P1 任务拆分
- T1.1 DB：`InstructionTask` 模型 + 仓储。
- T1.2 `src/core/taskqueue.py`：双车道优先级队列（持久化、线程安全）。
- T1.3 `src/core/dispatch.py`：`InstructionHub`（submit / enqueue / worker / 状态回写）。
- T1.4 6 个模块 Agent（`src/agents/modules/`），内部通过 `Orchestrator.run_single()` 调用 13 功能 Agent + 新工具。
- T1.5 `Orchestrator` 增加 `module_agents` 注册与 `run_module(name, instruction)`。
- T1.6 API：`/api/v1/instructions/submit`、`/instructions/{id}`、`/admin/console`。
- T1.7 测试：优先级顺序、模块指令执行。

### P4 任务拆分
- T4.1 `start.sh`/`start.bat` + `geo-agent.service` + nginx 示例。
- T4.2 健康检查 `/healthz`。
- T4.3 `DEPLOY.md` + 更新 `.env.example`。
- T4.4 自包含校验：`pip install .` 最小环境可装，不内置密钥。
- T4.5 干净容器/VM 冒烟验证"上传 → bash start.sh → 全功能可用"。
- T4.6 更新归档包 + zip。

### P0 任务拆分
- T0.1 知识图谱与实体（`src/core/kg/`：EntityExtractor/ConsistencyCheck/KnowledgeGraph）。
- T0.2 三维度品牌诊断（增强 geo_diagnostic）。
- T0.3 竞品真实监测（search_tool.competitor_monitor 真实+fallback）。
- T0.4 内容质量校验（`src/tools/quality_tool.py`）。
- T0.5 测试。

### P2 任务拆分
- T2.1 factory 增加 tier/deploy_mode/base_url/token_budget + 降级 Mock。
- T2.2 新增 wenxin/zhipu/hunyuan 适配器。
- T2.3 MCP 模型路由（`mcp/client.py` 增 MCPBackedLLM）。
- T2.4 ModelProfile 表 + CRUD API + 绑定模块。
- T2.5 测试。

### P3 任务拆分
- T3.1 用户管理 API（注册/列表/禁用/角色）。
- T3.2 RBAC 增强（模块级 action 种子）。
- T3.3 控制台（极小 HTML 或仅 API）。
- T3.4 指令审计（InstructionTask 审计字段）。
- T3.5 测试。

### P5 任务拆分
- T5.1 监测爬虫集群适配 → PlatformProbe/CompetitorRadar。
- T5.2 自媒体发布 OAuth/API + WordPress → MediaPublisher。
- T5.3 地图/本地生活 GeoHash → CitySubstation。
- T5.4 CRM/ERP 通用 REST/Webhook。
- T5.5 闭环飞轮 Monitoring→AutoAttribution→ContentProduction。
- T5.6 测试（mock 外部依赖）。

## 7. 可行性与风险
- **可行性：高**。13 Agent 与编排、RBAC、调度、Dockerfile 均现成，新增以"模块编排层 + 新工具 + 配置表"叠加，不破坏 35 项测试。
- **风险**：真实 AI 平台监测受反爬/合规约束（优先官方 API）；自媒体发布需各平台授权（OAuth 密钥）；小模型本地化需算力；模型成本需 token 预算管控。
- **质量保障**：保留现有 35 测试，新增模块 Agent / 模型路由 / 控制台 / 部署脚本专项测试。
