"""B1 代理池（ProxyPool）：真实代理池优先，未配置则降级为直连（None）。

真实模式：从 PROXY_POOL_URL / PROXY_API_URL 拉取可用代理，供 crawler / publish 等
出站请求复用；拉取失败自动回退直连，保证主流程不中断。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from .base import IntegrationAdapter


class ProxyPool(IntegrationAdapter):
    """维护一组可用代理，并提供 requests 用的 proxies 字典。"""

    def _real_configured(self) -> bool:
        return bool(os.getenv("PROXY_POOL_URL") or os.getenv("PROXY_API_URL") or self._cfg())

    def _cfg(self) -> str:
        return settings_proxy_url()

    def get(self) -> Optional[str]:
        """返回一个代理地址（http://ip:port），未配置/失败返回 None（直连）。"""
        if not self._use_real():
            return None
        try:
            import requests

            url = os.getenv("PROXY_POOL_URL") or os.getenv("PROXY_API_URL") or self._cfg()
            resp = requests.get(url, timeout=5)
            resp.raise_for_status()
            text = resp.text.strip()
            proxy = self._extract(text)
            if proxy:
                return proxy if proxy.startswith("http") else f"http://{proxy}"
        except Exception:
            return None
        return None

    @staticmethod
    def _extract(text: str) -> Optional[str]:
        # 兼容 JSON {"proxy":"ip:port"} / {"data":"ip:port"} 或纯文本 ip:port
        try:
            obj = json.loads(text)
            for k in ("proxy", "data", "ip"):
                if isinstance(obj, dict) and obj.get(k):
                    return str(obj[k])
            if isinstance(obj, list) and obj:
                first = obj[0]
                return str(first.get("proxy") if isinstance(first, dict) else first)
        except Exception:
            pass
        if ":" in text:
            return text.splitlines()[0].strip()
        return None

    def proxies(self) -> Dict[str, str]:
        """返回 requests 可用的 proxies 字典（无代理时为空字典）。"""
        p = self.get()
        if not p:
            return {}
        return {"http": p, "https": p}


def settings_proxy_url() -> str:
    return os.getenv("PROXY_POOL_URL", "") or os.getenv("PROXY_API_URL", "")
