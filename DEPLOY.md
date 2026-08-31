# 维智 GEO/AEO 智能体 SAAS 系统 · 上传即运行部署手册

> 包名：`维智GEO-AEO 智能体SAAS系统 上传部署` ｜ 全量测试 68+ passed
> 默认 **Mock 模式**：无需任何 API Key，开箱即跑；填 Key 后自动切换真实大模型。

---

## 0. 重要：为什么不用 Cloudflare Pages 直接传
Cloudflare Pages 是**静态文件托管**，不会执行 Python；把源码包传上去只会 404。
Cloudflare 免费版**无法**“上传 Python 即运行”。能跑后端的 Cloudflare 方案只有 Tunnel（需你先在本机/服务器跑起服务）或 Containers（付费）。
因此本系统采用「容器化一键部署平台」实现“像传网站一样上传即运行”，可选 **PandaStack / Render**（均免费、跑我们的 `Dockerfile`）。详见 `PANDASTACK部署手册.md` 与 `RENDER部署手册.md`。

---

## 1. 方案 A（推荐）：PandaStack 容器化部署
1. 把本包推到 GitHub（根含 `Dockerfile`、`pandastack.json`）。
2. PandaStack → Create New Project → **Run as Container** → Runtime **Docker**。
3. 环境变量：`PORT=8080`、`PROVIDER=mock`、`SCHEDULER_ENABLED=true`、`REQUIRE_AUTH=false`、`CORS_ORIGINS=*`。
4. Advanced：Health Check Path=`/healthz`、Dockerfile Path=`./Dockerfile`。
5. Deploy → 得 `https://<项目名>.pandastack.app`。完整步骤见 `PANDASTACK部署手册.md`。

## 2. 方案 B：Render 上传即运行
1. 把本包推到 GitHub（私有亦可）。
2. Render 控制台 → New → Blueprint → 选仓库 → 自动读取 `render.yaml`（Docker 构建，端口 8080，健康检查 `/healthz`）。
   - 或 New → Web Service → Runtime 选 Docker → 连同一仓库。
3. 部署完成后获得 `https://<你的服务>.onrender.com`：
   - 落地页 `/`、登录页 `/login`、控制台 `/console`、管理后台 `/admin`、接口文档 `/docs`
   - 免费层 15 分钟无访问会休眠（冷启数秒），符合演示/试用。
4. 默认管理员 **Admin / 123456789**，首次登录强制修改密码后二次进入。
5. 接真实模型：在 Render 环境变量填 `PROVIDER`/`*_API_KEY`/`*_BASE_URL`，或将 `REQUIRE_AUTH` 置 `true` 并在「管理后台 → 模型绑定」按模块选大/小模型(API/MCP)。

## 3. 方案 C：本地/自有服务器 + Cloudflare Tunnel（纯 Cloudflare 边缘）
```bash
pip install -e .
cp .env.example .env
bash start.sh
# 另开终端：cloudflared tunnel --url http://localhost:8080
```
获得 `https://<随机>.trycloudflare.com` 即可对外访问（关闭即下线）。

## 4. 最小运行（三步，任意能跑 Python/Docker 的地方）
```bash
pip install -e .          # 或 pip install -r requirements.txt
cp .env.example .env       # 可选，默认 Mock
bash start.sh              # Windows 双击 start.bat
```
访问：接口文档 `http://<服务器>:8080/docs`，存活 `http://<服务器>:8080/healthz`。

## 5. 用户与操作控制台
- 演示账号 Admin / 123456789（首次登录强制改密）。
- 网页控制台：`/login` 登录 → `/console` 6 大模块指令工作台（下发→高优执行→看结果）→ `/admin` 用户/模型/审计管理。
- 在 `/docs` 点 Authorize，或直接带 `?username=Admin&password=...` 调业务接口。

## 6. 6 大模块指令（用户指令优先于自动任务）
knowledge_asset / insight_strategy / content_production / distribution / monitoring / optimization
- 下发：`POST /api/v1/instructions/submit` → 执行：`POST /api/v1/instructions/{id}/process`
- 指令走高优车道，优先于 Scheduler 自动任务（飞轮默认开启）。

## 7. 模型路由与大小模型（API/MCP）
- `GET /api/v1/models` 查看供应商；`/api/v1/model-profiles` 画像 CRUD/绑定（API Key 脱敏）。
- 部署方式 `deploy_mode`：api / local(Ollama) / mcp；层级 `tier`：large / small。
- 用量统计：`GET /api/v1/model-profiles/usage`。

## 8. 安全（上线必做）
- 生产环境 `.env` 置 `REQUIRE_AUTH=true` 并设置 `SECRET_KEY`（否则用临时开发密钥）。
- 收敛 `CORS_ORIGINS`，不要长期用 `*`。
- 生产数据库（MySQL/MongoDB + pgvector）、密钥库（Vault/云 Secret）、HTTPS/Access。

## 9. 容器部署（Docker）
```bash
docker build -t geo-agent .
docker run -p 8080:8080 -e PORT=8080 geo-agent
```
Dockerfile：安装依赖 → 自动建表 + 种子管理员 → 监听 `0.0.0.0:${PORT:-8080}`。
systemd：`cp geo-agent.service /etc/systemd/system/ && systemctl enable --now geo-agent`。
