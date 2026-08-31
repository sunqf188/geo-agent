"""GEO Agent 平台全局配置 (Pydantic Settings)。"""
from __future__ import annotations

from enum import Enum
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelProvider(str, Enum):
    MOCK = "mock"
    DOUBAO = "doubao"
    QWEN = "qwen"
    DEEPSEEK = "deepseek"
    KIMI = "kimi"
    WENXIN = "wenxin"
    ZHIPU = "zhipu"
    HUNYUAN = "hunyuan"
    LOCAL = "local"  # 本地/边缘推理（Ollama / llama.cpp / vLLM 等 OpenAI 兼容端点）
    CUSTOM = "custom"  # 自定义 / 任意 OpenAI 兼容端点（用户自填 base_url + model + key）


class VectorStoreType(str, Enum):
    CHROMA = "chroma"
    PGVECTOR = "pgvector"
    MILVUS = "milvus"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    provider: ModelProvider = ModelProvider.MOCK
    default_model: str = "default"

    # 各供应商配置
    doubao_api_key: str = ""
    doubao_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    doubao_model: str = "doubao-pro-32k"

    qwen_api_key: str = ""
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    kimi_api_key: str = ""
    kimi_base_url: str = "https://api.moonshot.cn/v1"
    kimi_model: str = "moonshot-v1-8k"

    # 新增供应商（文心一言 / 智谱 GLM / 腾讯混元），均 OpenAI 兼容网关
    wenxin_api_key: str = ""
    wenxin_base_url: str = "https://qianfan.baidubce.com/v2"
    wenxin_model: str = "ernie-4.5-turbo"

    zhipu_api_key: str = ""
    zhipu_base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    zhipu_model: str = "glm-4-plus"

    hunyuan_api_key: str = ""
    hunyuan_base_url: str = "https://api.hunyuan.cloud.tencent.com/v1"
    hunyuan_model: str = "hunyuan-turbo"

    # 本地/边缘推理（P1-C：私有化部署 / 去 API 依赖；默认 Ollama 兼容端点）
    local_base_url: str = "http://localhost:11434/v1"
    local_model: str = "local-model"
    local_api_key: str = ""

    embedding_model: str = "default"

    # MCP 集成（可选；配置后由外部 MCP 服务接管 RAG/追踪能力）
    mcp_enabled: bool = False
    mcp_rag_url: str = ""
    mcp_tracker_url: str = ""

    # 调度器（周期监测/周报/告警/闭环飞轮；默认开启基础飞轮，演示可关闭）
    scheduler_enabled: bool = True
    scheduler_interval: int = 3600

    vector_store: VectorStoreType = VectorStoreType.CHROMA
    chroma_path: str = "./.chroma"
    milvus_uri: str = "./milvus.db"  # 本地 lite 模式（pymilvus MilvusClient），或 http://host:19530

    # B 类外部真实集成开关（缺配置则自动降级 Mock）
    proxy_pool_url: str = ""  # 代理池拉取地址（返回 ip:port 或 {"proxy": "ip:port"}）
    ragflow_api_key: str = ""  # RAGFlow 文档解析（真实版）
    ragflow_base_url: str = "http://localhost:9380"  # RAGFlow 服务地址

    # 安全（默认关闭鉴权以保留零配置可跑；生产环境置 require_auth=true 并配置 secret_key）
    require_auth: bool = False
    secret_key: str = ""
    cors_origins: List[str] = ["http://localhost:3000"]

    # 限流（仅在 require_auth=true 时生效；测试通过 RATE_LIMIT_ENABLED=false 关闭）
    rate_limit_enabled: bool = True
    rate_limit: int = 200

    # P2-B / 白皮书 5：Token 成本优化
    semantic_cache_enabled: bool = True
    semantic_cache_size: int = 256          # LRU 容量
    semantic_cache_threshold: float = 0.92  # 语义相似命中阈值（余弦）
    default_token_budget: int = 0           # 单任务 token 上限，0=不限制
    max_iterations: int = 8                 # 单 Agent 工具/推理迭代安全上限
    tool_output_max_chars: int = 4000       # 工具输出预处理截断上限
    dynamic_route_threshold: float = 0.6    # G6 动态路由：复杂度 >= 阈值走大模型，否则小模型

    # P4-E / 白皮书「多模态增强」：可插拔真实多模态 / OCR 端点（留空走 Mock）
    multimodal_image_url: str = ""
    multimodal_audio_url: str = ""
    multimodal_video_url: str = ""
    ocr_url: str = ""

    log_level: str = "INFO"


settings = Settings()
