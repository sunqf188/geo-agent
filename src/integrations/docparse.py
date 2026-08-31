"""B3 文档解析（RAGFlow）：真实文档解析优先，未配置/失败降级本地 loader（Mock）。

真实模式：将文档上传至 RAGFlow 数据集并触发解析，取回结构化 chunk；
失败（无 Key / 网络异常）自动回退到本地 loader，保证知识库上传主流程可用。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

from .base import IntegrationAdapter


class RAGFlowParser(IntegrationAdapter):
    def _real_configured(self) -> bool:
        from ..core.config import settings

        return bool(settings.ragflow_api_key)

    def parse(self, path: str) -> List[Dict[str, Any]]:
        if not self._use_real():
            return self._fallback(path)
        try:
            return self._parse_real(path)
        except Exception:
            return self._fallback(path)

    def _fallback(self, path: str) -> List[Dict[str, Any]]:
        from ..core.rag.loader import load_document

        return load_document(path)

    def _parse_real(self, path: str) -> List[Dict[str, Any]]:
        from ..core.config import settings

        import requests

        base = settings.ragflow_base_url.rstrip("/")
        headers = {"Authorization": f"Bearer {settings.ragflow_api_key}"}
        # 1) 获取/创建数据集
        ds_name = "geo_kb"
        ds_id = self._ensure_dataset(base, headers, ds_name)
        # 2) 上传文档
        doc_id = self._upload(base, headers, ds_id, path)
        # 3) 触发解析
        requests.post(f"{base}/v1/datasets/{ds_id}/documents/{doc_id}/parse",
                      headers=headers, json={}, timeout=30).raise_for_status()
        # 4) 拉取 chunk
        out: List[Dict[str, Any]] = []
        page = 1
        while True:
            r = requests.get(f"{base}/v1/datasets/{ds_id}/chunks", headers=headers,
                             params={"page": page, "page_size": 100}, timeout=30)
            r.raise_for_status()
            data = r.json().get("data", {})
            docs = data.get("docs", []) if isinstance(data, dict) else []
            if not docs:
                break
            for d in docs:
                text = d.get("content_with_weight") or d.get("content") or ""
                if text:
                    out.append({"text": text, "metadata": {"source": os.path.basename(path),
                                                            "ragflow": True}})
            if len(docs) < 100:
                break
            page += 1
        return out or self._fallback(path)

    @staticmethod
    def _ensure_dataset(base: str, headers: Dict[str, str], name: str) -> str:
        import requests

        r = requests.get(f"{base}/v1/datasets", headers=headers, params={"name": name}, timeout=30)
        r.raise_for_status()
        data = r.json().get("data", [])
        if data:
            ds = data[0] if isinstance(data, list) else data
            return ds["id"]
        r = requests.post(f"{base}/v1/datasets", headers=headers,
                          json={"name": name, "permission": "me"}, timeout=30)
        r.raise_for_status()
        return r.json()["data"]["id"]

    @staticmethod
    def _upload(base: str, headers: Dict[str, str], ds_id: str, path: str) -> str:
        import requests

        with open(path, "rb") as f:
            r = requests.post(f"{base}/v1/datasets/{ds_id}/documents",
                              headers=headers,
                              files={"file": (os.path.basename(path), f)},
                              timeout=60)
        r.raise_for_status()
        return r.json()["data"]["id"]


def parse_document(path: str) -> List[Dict[str, Any]]:
    """统一入口：真实 RAGFlow 优先，否则本地解析。"""
    return RAGFlowParser().parse(path)
