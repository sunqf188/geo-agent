# 维智 GEO/AEO 智能体 SAAS 系统 · PandaStack 平台界面级部署操作手册

> 平台：PandaStack（容器化 / Python 应用托管，类似 Render / Railway）。本系统用 Docker 模式部署，仓库根已含 `Dockerfile` 与 `pandastack.json`。
> 默认 **Mock 模式零配置可跑**；填 Key 后切换真实大模型。

> ⚠️ **免费档重要提示（先读）**
> - PandaStack 免费容器层 **15 分钟无流量会休眠**，下次请求需 30~60s 冷启动 → **不是 7×24 常驻**。
> - 节点在**海外**（EU / US / ASIA），**中国大陆访问会慢甚至被墙** → 不适合作为国内常驻生产。
> - 因此本路线**仅适合海外演示 / 备选**。若需「国内 + 常驻 + 低费」，请改用国内轻量服务器 Docker 方案（见 DEPLOY.md 方案 D）。
> - 免费层资源 **0.25 CPU / 0.5 GB RAM**，跑 Chroma + LangChain 有 OOM 风险，必要时升配或挂外部向量库。

---

## 〇、准备（一次性）
1. 把本仓库推到 **GitHub 公开仓库**（根含 `Dockerfile`、`pandastack.json`、`requirements.txt`、源码）。
2. 仓库根 `pandastack.json` 已为你预填，部署向导会**自动读取**，无需手填：
   - `type: container`、`language: docker`
   - `dockerfilePath: ./Dockerfile`、`healthCheckPath: /healthz`
   - `env`：`PORT=8080`、`PROVIDER=mock`、`SCHEDULER_ENABLED=true`、`REQUIRE_AUTH=false`、`CORS_ORIGINS=*`
3. 打开控制台：**https://dashboard.pandastack.io**（注册 / 登录）。

---

## 一、方式 A：控制台「Run as Container」逐步操作（推荐，最贴合现有包）

### ① 进入项目页
- 登录后到达 Dashboard（概览：项目状态、资源用量 CPU/内存/存储/网络、部署历史、近期活动）。
- 点击左侧/顶部 **Projects** → 进入 `https://dashboard.pandastack.io/projects`。

### ② 新建项目
- 点击右上角 **「Add New Project」**（或「Create New Project」）。
- 在弹出的仓库选择中，**选择你的 GitHub 仓库**（需先在 PandaStack 授权连接 GitHub；私有库需安装 GitHub App）。

### ③ 开启容器模式
- 表单中出现 **「Run as Container」开关（Toggle）** → **打开（ON）**。
  - 关闭时是「静态网站」模式（不能跑 Python），务必保持开启。

### ④ 填写基础配置（Basic Settings）
| 字段 | 界面提示 | 填什么 |
|---|---|---|
| Project name | 4–12 位小写、可含连字符 | `geo-agent-platform` |
| Branch | 部署分支 | `main` |
| Runtime | Node.js / Python / Go / **Docker** | 选 **Docker** |
| Region | EU / US / ASIA | 选离用户近的（如 `ASIA`） |

### ⑤ 构建配置（Docker Integration → Build Settings）
- **Build context directory（构建上下文）**：`./`
- **Dockerfile location（Dockerfile 路径）**：`./Dockerfile`（与 `pandastack.json` 一致）
- Build arguments：留空

### ⑥ 运行配置（Runtime Settings）
> ⚠️ **关键：Container commands（容器启动命令）必须留空！**
> 该栏一旦填写（如 `python -m uvicorn ...`），会**覆盖 Dockerfile 的 CMD**，导致跳过 `python scripts/migrate.py` → 数据库表不建、Admin 用户不生成 → 登录/首页报错。
> 正确启动链完全由 **Dockerfile 的 CMD** 负责：`python scripts/migrate.py`（建表 + 种子管理员 Admin/123456789）` && uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT:-8080}`。
> 同理，`pandastack.json` **不需要也不会使用** `buildCommand` / `startCommand` 这两个键（docker 类型下构建与启动一律由 Dockerfile 完成，manifest 里的这两个键会被忽略）。本仓库提交的 `pandastack.json` 即规范基线，请勿自行添加。

- **Container commands（启动命令）**：**留空**（由 `Dockerfile` 的 `CMD` 负责：先 `migrate.py` 建表+种子管理员，再 `uvicorn --port $PORT`）。
- **Environment variables（环境变量）**：逐条点「+ Add」，填入：
  - `PORT` = `8080`
  - `PROVIDER` = `mock`
  - `SCHEDULER_ENABLED` = `true`
  - `REQUIRE_AUTH` = `false`
  - `CORS_ORIGINS` = `*`
- **Health check path（健康检查路径）**：填 `/healthz`（接口返回 `{"status":"ok"}`）。
- **Volume mounts / PVCs（可选持久化）**：若不想重启丢数据，挂一块 PVC，挂载到容器内 `/app/.geo.db` 与 `/app/.chroma`。

### ⑦ 选择资源（Choose Resources）
- 免费层：**0.25 CPU / 0.5 GB RAM**（可试跑；若 chromadb+langchain 内存不足出现 OOM，改选更大规格如 1 CPU / 2 GB）。

### ⑧ 部署
- 点击 **「Deploy Container Site」** 按钮。
- 界面开始**实时流式日志**：`docker build` → 启动容器。状态依次 `queued → building → deploying → live`。
- 部署完成后，平台分配一个安全域名（形如 `https://<项目名>.pandastack.app` 或 `*.pandastack.io`），在项目的 Deployment 详情页查看。

---

## 二、方式 B：Apps（Git 驱动 Python 托管，备选）
> 适合想用「自动检测框架 + 推送即部署」的场景；本系统更推荐上面的 Docker 容器方式。

1. **Create App** → 连 GitHub 仓库（私有需装 GitHub App）。
2. framework 选 `python`（或留空自动检测）；install 用 `requirements.txt`。
3. **start_command（必填）**：
   ```
   sh -c "python scripts/migrate.py && uvicorn src.api.main:app --host 0.0.0.0 --port $PORT"
   ```
   （`$PORT` 由平台注入，默认 3000；可在 port 字段设为 8080）
4. 加同样的环境变量（`PROVIDER=mock` 等）。
5. 部署为 blue-green，推送自动重建；`auto_hibernate` 默认开（空闲 15 分钟休眠）。

---

## 三、一键部署按钮（给用户 / 同事用）
在仓库 `README.md` 顶部加徽章，别人点一下即部署：
```
[![Deploy to PandaStack](https://dashboard.pandastack.io/deploy)](https://dashboard.pandastack.io/deploy?repo=<你的GitHub用户名>/<仓库名>)
```
- 用户点徽章 → 跳到 `dashboard.pandastack.io/deploy`（仓库已预填）→ 登录 → **向导自动读取仓库根 `pandastack.json`**，把项目名、Dockerfile 路径、健康检查、环境变量全部预填 → 一键部署自己的副本。
- 容器部署向导会**提示填写 `PORT`**，我们用 `pandastack.json` 已预置 `PORT=8080`，无需手填。

---

## 四、部署后控制台可做的操作（界面）
- **Start / Pause**：随时启停项目（Pause 可能释放资源 / 影响计费）。
- **Monitor status**：查看实时部署状态与资源占用。
- **Deployment history**：在 `https://dashboard.pandastack.io/projects/<项目名>` 看历史部署、回滚（rollback）。
- **Logs**：容器运行日志实时查看，定位启动 / 健康检查失败。
- **Environment variables**：上线时改为 `REQUIRE_AUTH=true`、加 `SECRET_KEY`、收敛 `CORS_ORIGINS`，保存即触发重建。

---

## 五、验证访问
- 落地页：`https://<项目名>.pandastack.app/`
- 健康检查：`/healthz` → `{"status":"ok"}`
- 登录：`/login`，账号 **Admin / 123456789**（首次强制改密 → 二次登录）
- 控制台 `/console`、管理后台 `/admin`、接口文档 `/docs`

---

## 六、接真实大模型（界面操作）
在 **Environment variables** 增加 `QWEN_API_KEY` / `DEEPSEEK_API_KEY` / `WENXIN_API_KEY` 等（Base URL 用 `.env.example` 默认值）→ 保存重建；或在 `/admin`「模型绑定」按模块选大/小模型 + API/MCP。

---

## 七、安全上线
- `REQUIRE_AUTH` 改 `true`，并加 `SECRET_KEY=随机长串`（否则用临时开发密钥）。
- `CORS_ORIGINS` 从 `*` 收敛为你的域名。
- 正式数据挂 PVC 或换外部数据库（MySQL / MongoDB + pgvector）。

---

## 八、常见问题
- **端口 / 健康检查失败**：确认 `PORT` 与 Health Check Path = `/healthz`，且 `Dockerfile` 监听 `0.0.0.0:$PORT`。
- **免费层 OOM（内存不足）**：升 Standard（1 CPU / 2 GB）再部署；或关 Chroma 改用外部 `pgvector`（`VECTOR_STORE=pgvector`）。
- **数据重启清空**：挂 PVC 或外部库（SQLite/Chroma 在容器临时盘，休眠/重建会丢）。
- **国内访问慢 / 打不开**：节点在海外；国内常驻请走国内轻量服务器方案（DEPLOY.md 方案 D）。
- **登录/首页报错、Admin 不存在**：几乎都是「Container commands 被填了启动命令」导致跳过 `migrate.py`。把该栏**留空**重部署即可。
