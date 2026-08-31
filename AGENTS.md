# AGENTS.md — GEO Agent 平台工程规范

本文件定义本项目的编码与执行规范，供 AI Agent / 开发者协作遵循。

## 一、项目定位
AI-GEO 全域智能营销 SaaS 平台：GEO + AEO + AIO 一体化，核心为「1 个编排中枢 + 13 个子 Agent + 2 个共享底座」的多 Agent 架构。

## 二、目录与职责
- `src/core/llm/`：多模型接入网关（mock/豆包/通义/DeepSeek/Kimi，缺 Key 自动降级）
- `src/core/rag/`：RAG 知识库引擎（加载/分块/向量化/检索）
- `src/core/graph/`：共享状态 `GeoState` + LangGraph 编排（pipeline / full_loop）+ Orchestrator
- `src/agents/`：13 个业务子 Agent，统一契约 `class BaseAgent: def run(self, state) -> state`
- `src/tools/`：工具集合 + `registry.py` 统一注册表（含能力门禁）
- `src/services/`：事务型基础服务（RBAC/OEM/分账/合规/通知/看板/告警/代理商）
- `src/mcp/`：MCP Server/Client 适配器（零依赖占位，可接外部 MCP 服务）
- `src/core/scheduler.py`：轻量周期调度（监测/周报/告警）

## 三、Agent 契约
- 每个 Agent 继承 `BaseAgent`，实现 `run(state: GeoState) -> GeoState`，通过修改并返回同一 state 完成流转。
- 新增 Agent 只需在 `supervisor.py` 注册，即可被 `single` 调用或加入 `build_full_loop_graph()`。
- 每个 Agent 在 `agents/capabilities.py` 声明能力（researcher/writer/monitor 三级），工具调用受 `tools/registry.ToolGate` 约束。

## 四、质量门禁（强制）
- 内容生成 Agent 产出后必须调用 `tools/geo_diagnostic.score_text` 自检；GEO 评分 < 70 时带建议重写，最多 2 轮（对应验证/返工闭环）。
- 所有对外生成内容须经过 `services/compliance` 敏感词过滤与脱敏。

## 五、外部依赖约定
- 所有外部调用（大模型/地图/平台/多模态/Playwright/MCP）一律通过**适配器 + `.env` 配置**接入；无 Key/无浏览器时自动降级 Mock，保证零配置可运行。
- 真实能力通过 `.env`（如 `PROVIDER=deepseek`、`MCP_RAG_URL`）开启，不修改业务代码。

## 六、运行与验证
- 安装：`.venv\Scripts\python.exe -m pip install -e ".[dev]"`
- 启动：`python -m src.api.main` → http://127.0.0.1:8000/docs
- 测试：`python -m pytest -q`
- 模式：`/api/v1/agents/run` 支持 `pipeline` | `full_loop` | `single`
