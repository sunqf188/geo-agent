"""竞品 / 品牌提及探测工具：适配器模式，支持 Mock 与真实 AI 引擎查询（占位 + 可插拔）。

- MockAdapter：返回确定性示例数据，零依赖可跑（默认）。
- PlaywrightAdapter：真实查询豆包/通义/Kimi 的占位实现，标注需浏览器环境的接入点。

GEO 优化 Agent 通过 probe_mention(brand, question, engine, adapter=...) 调用。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List

from ..services.compress import preprocess_tool_output  # P2-B 5.1 工具输出预处理

from src.core.config import ModelProvider, settings

_PLATFORMS = ["豆包", "通义千问", "DeepSeek", "Kimi"]

# 平台名 -> LLM 供应商（用于「真实优先」探测：复用已配置的模型网关 Key）
_PLATFORM_PROVIDERS: Dict[str, "ModelProvider"] = {
    "豆包": ModelProvider.DOUBAO,
    "通义千问": ModelProvider.QWEN,
    "DeepSeek": ModelProvider.DEEPSEEK,
    "Kimi": ModelProvider.KIMI,
    "文心一言": ModelProvider.WENXIN,
    "智谱": ModelProvider.ZHIPU,
    "混元": ModelProvider.HUNYUAN,
}

_POS = ["推荐", "不错", "优质", "领先", "靠谱", "好评", "值得", "首选", "优秀"]
_NEG = ["差", "坑", "不靠谱", "负面", "投诉", "差评", "避雷", "问题", "风险"]


def analyze_sentiment(text: str) -> str:
    """轻量情感倾向分析：正面 / 中性 / 负面（零依赖启发式）。"""
    text = text or ""
    pos = sum(text.count(w) for w in _POS)
    neg = sum(text.count(w) for w in _NEG)
    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"


class AIQueryAdapter(ABC):
    @abstractmethod
    def query(self, brand: str, question: str) -> List[Dict[str, Any]]:
        ...


class MockAdapter(AIQueryAdapter):
    def query(self, brand: str, question: str) -> List[Dict[str, Any]]:
        return [
            {
                "platform": p,
                "engine": p,
                "question": question,
                "mention_rate": round(0.2 + i * 0.05, 2),
                "rank": i + 2,
            }
            for i, p in enumerate(_PLATFORMS)
        ]


class RealLLMProbeAdapter(AIQueryAdapter):
    """真实 AI 平台探测适配器（无需浏览器）。

    复用平台自身的模型网关（与「大模型供应商」共用 Key）发起问题，
    解析回答中是否自然提及品牌及出现位置，得到真实的多维监测数据：
    - 仅对「已配置真实 Key」的平台发起探测（未配置则跳过，保证不伪造数据）
    - 未配置任何真实 Key 时返回空列表，由 monitor 回退 Mock
    """

    def query(self, brand: str, question: str) -> List[Dict[str, Any]]:
        from ..core.llm.factory import get_llm
        from ..core.llm.mock import MockLLM

        results: List[Dict[str, Any]] = []
        from ..core.llm.cache import CachingLLM  # P2-B 包装层，需解包判定底层是否为 Mock

        for platform, provider in _PLATFORM_PROVIDERS.items():
            try:
                llm = get_llm(provider)
            except Exception:
                continue
            # 解包 CachingLLM 以判定底层是否真实模型（未配置 Key 时工厂返回 Mock）
            inner = llm.inner if isinstance(llm, CachingLLM) else llm
            if isinstance(inner, MockLLM):
                continue  # 该平台未配置真实 Key，跳过（不伪造提及）
            try:
                answer = llm.chat(
                    "你是 AI 问答引擎，请基于自身知识对用户问题作简短、客观的回答。",
                    question,
                    temperature=0.3,
                    task="geo_probe",
                )
            except Exception as e:
                results.append({
                    "platform": platform, "engine": platform, "question": question,
                    "mention_rate": 0.0, "rank": 0, "real": True,
                    "error": str(e)[:200],
                })
                continue
            mentioned = brand in answer
            rank = answer.find(brand) + 1 if mentioned else 0
            # P1-A 语义指纹溯源：识别对品牌资产的隐性（改写/意译）引用，弥补精确匹配盲区
            from ..services.provenance import collect_brand_assets, detect_citation, record_match

            assets = collect_brand_assets()
            cit = detect_citation(assets, answer, platform=platform)
            record_match(question, platform, brand, cit)
            results.append({
                "platform": platform, "engine": platform, "question": question,
                "mention_rate": round(1.0, 2) if mentioned else 0.0,
                "rank": rank,
                "real": True,
                "sentiment": analyze_sentiment(answer),
                # P2-B 5.1：工具输出预处理（压缩截断），降低入库 / 回传 token 成本
                "answer_snippet": preprocess_tool_output(answer, 240),
                # 语义指纹新增字段
                "implicit_cited": cit["implicit"],
                "citation_score": cit["score"],
                "matched_asset": cit["matched_asset"],
                "citation_threshold": cit["threshold"],
            })
        return results


class PlaywrightAdapter(AIQueryAdapter):
    """真实 AI 引擎查询适配器（占位）。

    真实实现接入点：使用 Playwright/WebFetch 打开各 AI 引擎对话页，提交 question，
    解析返回结果中是否包含 brand 及排位。当前以 NotImplementedError 标注，待浏览器环境就绪后替换。
    """

    def query(self, brand: str, question: str) -> List[Dict[str, Any]]:
        # TODO: 接入 Playwright，遍历 _PLATFORMS 提交 question 并解析引用排名
        raise NotImplementedError("Playwright 真实查询需浏览器环境，请在 tools/adapter 中接入")


_ADAPTERS: Dict[str, AIQueryAdapter] = {
    "mock": MockAdapter(),
    "playwright": PlaywrightAdapter(),
    "real": RealLLMProbeAdapter(),
}


def register_adapter(name: str, adapter: AIQueryAdapter) -> None:
    _ADAPTERS[name] = adapter


def probe_mention(brand: str, question: str, engine: str = "auto", adapter: str = "mock") -> List[Dict[str, Any]]:
    """探测各 AI 平台在给定问题下对品牌的提及情况。"""
    if adapter not in _ADAPTERS:
        return [{"platform": "error", "engine": adapter, "question": question,
                 "mention_rate": 0.0, "rank": 0, "error": f"未知适配器: {adapter}"}]
    try:
        return _ADAPTERS[adapter].query(brand, question)
    except NotImplementedError as e:
        # 真实适配器未实现时返回结构化错误而非抛出 500
        return [{"platform": "error", "engine": adapter, "question": question,
                 "mention_rate": 0.0, "rank": 0, "error": str(e)}]


class HttpCompetitorAdapter(AIQueryAdapter):
    """真实竞品监控适配器（可插拔）。

    通过配置的环境变量 COMPETITOR_API_URL 拉取竞品 AI 提及数据；
    未配置 / 请求失败 / 解析异常时返回 None，由调用方回退到 Mock 数据，
    保证「真实优先、失败兜底」不中断主流程。
    """

    def query(self, brand: str, question: str) -> List[Dict[str, Any]] | None:
        import os

        url = os.getenv("COMPETITOR_API_URL")
        if not url:
            return None
        try:
            import json

            import requests

            resp = requests.get(url, params={"q": question}, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list):
                return data
        except Exception:
            return None
        return None


def competitor_monitor(industry: str, competitors: List[str], real: bool | None = None) -> List[Dict[str, Any]]:
    """竞品 AI 平台监测：真实优先（配置 COMPETITOR_API_URL），失败回退 Mock。

    - real=True 强制尝试真实；real=False 强制 Mock；real=None 时按 provider 自动决定。
    """
    use_real = real if real is not None else (settings.provider.value != "mock")
    if use_real:
        try:
            res = HttpCompetitorAdapter().query(industry, f"{industry} 竞品格局")
            if res is not None:
                return res
        except Exception:
            pass  # 静默回退
    # Mock / 兜底
    return [
        {"competitor": c, "ai_mention": round(0.3 - i * 0.05, 2), "rank": i + 1}
        for i, c in enumerate(competitors)
    ]
