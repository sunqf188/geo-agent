"""本地/边缘推理连接器（P1-C）：对接 Ollama / llama.cpp / vLLM 等 OpenAI 兼容端点。

让「私有化部署 / 去 API 依赖 / 无 GPU 也能跑（CPU llama.cpp）」真正可用：
- 仅依赖 `base_url`（默认 Ollama 的 http://localhost:11434/v1）+ model，`api_key` 可选；
- 构建或调用失败时由 factory 自动降级 Mock，保证流水线不中断；
- `chat` 走 /chat/completions，`embed` 走 /embeddings，与现有 BaseLLM 接口一致。
"""
from __future__ import annotations

from typing import List

from .base import BaseLLM


class LocalLLM(BaseLLM):
    def __init__(self, model: str = "local-model", base_url: str = "http://localhost:11434/v1",
                 api_key: str = "", timeout: int = 60):
        super().__init__(model=model, base_url=base_url, api_key=api_key)
        self.timeout = timeout

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def chat(self, system: str, user: str, temperature: float = 0.7, task: str = "") -> str:
        try:
            import requests

            url = self.base_url.rstrip("/") + "/chat/completions"
            payload = {
                "model": self.model or "local-model",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
            }
            r = requests.post(url, headers=self._headers(), json=payload, timeout=self.timeout)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e:  # 端点不可达/报错 → 回落 Mock，保证流水线不中断
            import logging

            logging.getLogger(__name__).warning("本地 LLM 调用失败，回落 Mock: %s", e)
            from .mock import MockLLM

            return MockLLM().chat(system, user, temperature=temperature, task=task)

    def embed(self, texts: List[str]) -> List[List[float]]:
        try:
            import requests

            url = self.base_url.rstrip("/") + "/embeddings"
            out = []
            for t in texts:
                payload = {"model": self.model or "local-model", "input": t}
                r = requests.post(url, headers=self._headers(), json=payload, timeout=self.timeout)
                r.raise_for_status()
                out.append(r.json()["data"][0]["embedding"])
            return out
        except Exception as e:  # 端点不可达/报错 → 回落 Mock 向量
            import logging

            logging.getLogger(__name__).warning("本地 embedding 调用失败，回落 Mock: %s", e)
            from .mock import MockLLM

            return MockLLM().embed(texts)
