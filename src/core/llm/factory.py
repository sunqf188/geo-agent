"""LLM 工厂：按供应商/模型画像构建对应实现，支持大/小模型、API/本地/MCP 部署与自动降级 Mock。

P8-A：新增「模块级模型上下文」。编排中枢在调度某模块的功能 Agent 时设置
`current_module` 上下文变量，使模块内所有 `get_llm()` 调用自动取该模块绑定的
模型画像（tier 大/小、deploy_mode api/mcp、base_url、api_key），从而让
「每个 Agent 可独立选择大/小模型 + API/MCP」真正生效。
"""
from __future__ import annotations

import contextvars
import logging
from typing import Callable, Optional

from ..config import ModelProvider, settings
from .base import BaseLLM
from .mock import MockLLM
from .profile import ModelProfile
from .usage import record as _record_usage

_BUILDERS: dict[ModelProvider, Callable[[], BaseLLM]] = {}

# 模块级模型上下文：run_single 设置，legacy agents 的 get_llm() 自动读取
_current_module: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("geo_module", default=None)


def _register() -> None:
    from .deepseek import build as deepseek
    from .doubao import build as doubao
    from .hunyuan import build as hunyuan
    from .kimi import build as kimi
    from .local import LocalLLM
    from .qwen import build as qwen
    from .wenxin import build as wenxin
    from .zhipu import build as zhipu

    _BUILDERS[ModelProvider.MOCK] = lambda: MockLLM()
    _BUILDERS[ModelProvider.DOUBAO] = doubao
    _BUILDERS[ModelProvider.QWEN] = qwen
    _BUILDERS[ModelProvider.DEEPSEEK] = deepseek
    _BUILDERS[ModelProvider.KIMI] = kimi
    _BUILDERS[ModelProvider.WENXIN] = wenxin
    _BUILDERS[ModelProvider.ZHIPU] = zhipu
    _BUILDERS[ModelProvider.HUNYUAN] = hunyuan
    _BUILDERS[ModelProvider.LOCAL] = lambda: LocalLLM(
        model=settings.local_model, base_url=settings.local_base_url, api_key=settings.local_api_key
    )
    # G1：自定义端点仅用于枚举展示；真正构建走 _build_provider_llm 的 CUSTOM 分支（需 base_url）
    _BUILDERS[ModelProvider.CUSTOM] = lambda: MockLLM()


def _build_provider_llm(provider: Optional[ModelProvider], *, model: str = "", base_url: str = "",
                         api_key: str = "", deploy_mode: str = "api", token_budget: int = 0) -> BaseLLM:
    """核心构建器（无模块上下文、无递归）：按供应商/部署方式构建 LLM，缺 Key 自动降级 Mock。"""
    if not _BUILDERS:
        _register()

    if deploy_mode == "mcp":
        try:
            from ...mcp.client import MCPBackedLLM

            llm = MCPBackedLLM(url=base_url or settings.mcp_rag_url, model=model)
            _record_usage(provider or "mcp", model)
            return llm
        except Exception as e:  # pragma: no cover - MCP 可选
            logging.getLogger(__name__).warning("MCP 模型路由不可用，降级 Mock: %s", e)
            _record_usage("mock", model)
            return MockLLM()

    # P1-C：本地/边缘推理（Ollama/llama.cpp/vLLM 等 OpenAI 兼容端点）；可无 Key，直接连通
    if deploy_mode in ("local", "edge") or provider == ModelProvider.LOCAL:
        try:
            from .local import LocalLLM

            llm = LocalLLM(
                model=model or settings.local_model,
                base_url=base_url or settings.local_base_url,
                api_key=api_key or settings.local_api_key,
            )
            _record_usage("local", model)
            return llm
        except Exception as e:
            logging.getLogger(__name__).warning("本地/边缘 LLM 构建失败，降级 Mock: %s", e)
            _record_usage("mock", model)
            return MockLLM()

    # G1：自定义 / 任意 OpenAI 兼容端点（用户自填 base_url + model + key）
    if provider == ModelProvider.CUSTOM:
        try:
            from .openai_like import OpenAILikeLLM

            llm = OpenAILikeLLM(
                model=model or "gpt-4o-mini",
                base_url=base_url,
                api_key=api_key,
            )
            _record_usage("custom", model)
            return llm
        except Exception as e:
            logging.getLogger(__name__).warning("自定义 LLM 构建失败，降级 Mock: %s", e)
            _record_usage("mock", model)
            return MockLLM()

    provider = provider or settings.provider
    if provider == ModelProvider.MOCK:
        _record_usage("mock", model)
        return MockLLM()
    if not _has_key(provider) and not api_key:
        _record_usage(provider.value if hasattr(provider, "value") else str(provider), model)
        return MockLLM()
    builder = _BUILDERS.get(provider)
    if not builder:
        _record_usage(provider.value if hasattr(provider, "value") else str(provider), model)
        return MockLLM()
    try:
        llm = builder()
        if model:
            llm.model = model
        if base_url:
            llm.base_url = base_url
        if api_key:
            llm.api_key = api_key
        _record_usage(provider.value if hasattr(provider, "value") else str(provider), model)
        return llm
    except Exception as e:  # Key 失效/网络/依赖异常时回退 Mock，避免整图崩溃
        logging.getLogger(__name__).warning("构建真实 LLM(%s)失败，降级 Mock: %s", provider, e)
        _record_usage("mock", model)
        return MockLLM()


def _resolve_module_llm(module_key: str, role: str = "reasoning") -> Optional[BaseLLM]:
    """按 (模块, 任务角色) 读取绑定的模型画像并返回对应 LLM；无绑定/异常返回 None。

    P9-E 回退链：(module, role) → (module, reasoning) → ("", role) → ("", reasoning)，
    保证「同一模块内 reasoning 用大模型、embedding/classification 等用小模型」可独立绑定，
    且旧数据（仅 reasoning 或无 role）继续生效。仅采纳 status='active' 的画像。
    """
    try:
        from ..db.engine import SessionLocal
        from ..db.models import ModelProfile as MP

        with SessionLocal() as s:
            candidates = [
                (module_key, role),
                (module_key, "reasoning"),
                ("", role),
                ("", "reasoning"),
            ]
            for mkey, r in candidates:
                if not mkey:
                    continue
                prof = (
                    s.query(MP).filter_by(module=mkey, role=r, status="active").first()
                )
                if prof:
                    try:
                        provider = ModelProvider(prof.provider)
                    except ValueError:
                        provider = ModelProvider.MOCK
                    return _build_provider_llm(
                        provider, model=prof.model, base_url=prof.base_url,
                        api_key=prof.api_key, deploy_mode=prof.deploy_mode,
                        token_budget=prof.token_budget,
                    )
    except Exception as e:  # 数据库不可用时不阻塞主流程
        logging.getLogger(__name__).warning("读取模型画像失败，使用默认 LLM: %s", e)
    return None


def get_llm(provider: Optional[ModelProvider] = None, *, model: str = "", base_url: str = "",
            api_key: str = "", deploy_mode: str = "api", token_budget: int = 0,
            module_key: Optional[str] = None, role: str = "reasoning") -> BaseLLM:
    """获取 LLM 实例。

    - module_key/role 或模块上下文（current_module）命中时，优先返回该 (模块, 角色) 绑定的模型画像 LLM
      （实现「每个 Agent 可按任务角色独立选择大/小模型 + API/MCP」）。
    - role='embedding'/'classification'/'cleaning'/'validation' 用于小模型任务分流。
    - deploy_mode='mcp'：返回由外部 MCP 服务接管算力的 MCPBackedLLM（未安装 mcp 时降级 Mock）。
    - 真实供应商缺少 Key 或构建失败：自动降级为 Mock，保证可运行。
    """
    key = module_key or _current_module.get()
    if key:
        m = _resolve_module_llm(key, role)
        if m is not None:
            return _maybe_cache(m, token_budget)
    return _maybe_cache(
        _build_provider_llm(
            provider, model=model, base_url=base_url, api_key=api_key,
            deploy_mode=deploy_mode, token_budget=token_budget,
        ),
        token_budget,
    )


def _maybe_cache(llm: BaseLLM, token_budget: int = 0) -> BaseLLM:
    """P2-B：当开启语义缓存且底层非缓存包装时，套一层 CachingLLM 拦截重复调用。"""
    if not settings.semantic_cache_enabled:
        return llm
    from .cache import CachingLLM

    if isinstance(llm, CachingLLM):
        return llm
    try:
        return CachingLLM(llm, token_budget=token_budget)
    except Exception:
        return llm


def get_embed_llm(module_key: Optional[str] = None) -> BaseLLM:
    """获取用于向量化的小模型 LLM（embedding 角色）。

    优先取 (module, embedding) 绑定的小模型画像；无独立 embedding 画像时，**回落到轻量默认编码器
    （Mock/Chroma 小编码器）**，绝不误用大模型的 chat LLM 做 embedding，确保低成本。
    """
    key = module_key or _current_module.get()
    if key:
        m = _resolve_module_llm(key, "embedding")
        if m is not None:
            return m
    return _build_provider_llm(ModelProvider.MOCK)


def get_llm_from_profile(profile: ModelProfile) -> BaseLLM:
    """按模型画像解析 LLM（不经过模块上下文，避免递归）。"""
    try:
        provider = ModelProvider(profile.provider)
    except ValueError:
        provider = ModelProvider.MOCK
    return _build_provider_llm(
        provider, model=profile.model, base_url=profile.base_url,
        api_key=profile.api_key, deploy_mode=profile.deploy_mode,
        token_budget=profile.token_budget,
    )


def get_llm_for_module(module_key: str) -> BaseLLM:
    """返回某模块绑定的模型画像对应的 LLM；无绑定则回退全局默认。"""
    m = _resolve_module_llm(module_key)
    if m is not None:
        return m
    return _build_provider_llm(None)


def _has_key(provider: ModelProvider) -> bool:
    mapping = {
        ModelProvider.DOUBAO: settings.doubao_api_key,
        ModelProvider.QWEN: settings.qwen_api_key,
        ModelProvider.DEEPSEEK: settings.deepseek_api_key,
        ModelProvider.KIMI: settings.kimi_api_key,
        ModelProvider.WENXIN: settings.wenxin_api_key,
        ModelProvider.ZHIPU: settings.zhipu_api_key,
        ModelProvider.HUNYUAN: settings.hunyuan_api_key,
    }
    return bool(mapping.get(provider, ""))


def available_providers() -> list[str]:
    if not _BUILDERS:
        _register()
    return [p.value for p in _BUILDERS]
