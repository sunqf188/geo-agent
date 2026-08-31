"""自媒体发布适配（P5/T5.2）：多平台一键发布 / WordPress 推送，真实优先、失败回退 Mock。"""
from __future__ import annotations

import hashlib
import os
import re
import uuid
from typing import Any, Callable, Dict, List

import requests

from .base import IntegrationAdapter
from .proxy import ProxyPool

# 平台名 -> 真实连接器（可插拔）。默认仅 WordPress 官网博客实现，
# 其余平台通过环境变量 MEDIA_<平台>_URL 注入 webhook/开放接口地址后自动启用。
_CONNECTORS: Dict[str, Callable[[str, Dict[str, Any]], bool]] = {}


def register_connector(platform: str, fn: Callable[[str, Dict[str, Any]], bool]) -> None:
    """注册某平台的真实发布连接器：fn(url, content) -> 是否成功。"""
    _CONNECTORS[platform] = fn


def issue_trace(content: Dict[str, Any]) -> Dict[str, str]:
    """为内容签发 GEO-Trace 数字身份证（唯一 content_id + 指纹），落地 content_traces。"""
    title = str(content.get("title", ""))
    body = str(content.get("body", ""))
    content_id = uuid.uuid4().hex
    fingerprint = hashlib.sha256((title + body + content_id).encode("utf-8")).hexdigest()[:32]
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import ContentTrace

        with SessionLocal() as s:
            s.add(ContentTrace(content_id=content_id, fingerprint=fingerprint, title=title[:255]))
            s.commit()
    except Exception:
        pass  # 追踪表不可用不影响发布主流程
    return {"content_id": content_id, "fingerprint": fingerprint}


class MediaPublisher(IntegrationAdapter):
    """将内容发布到多平台与 WordPress。"""

    def _real_configured(self) -> bool:
        if os.getenv("MEDIA_WORDPRESS_URL") or os.getenv("MEDIA_API_URL"):
            return True
        # 任意 MEDIA_<平台>_URL 视为已配置真实连接器
        return any(k.startswith("MEDIA_") and k.endswith("_URL") for k in os.environ)

    def publish(self, content: Dict[str, Any], platforms: List[str] | None = None) -> Dict[str, Any]:
        platforms = platforms or ["微信", "小红书", "知乎", "官网博客"]
        if self._use_real():
            try:
                return self._publish_real(content, platforms)
            except Exception:
                pass
        # Mock 回退
        out = {
            "published_to": platforms,
            "blocked": [],
            "schedule": "2026-01-01T10:00:00",
            "mock": True,
            "trace": issue_trace(content),
        }
        self._track(platforms, content, ok=True)
        return out

    def _track(self, platforms: List[str], content: Dict[str, Any], ok: bool) -> None:
        """G11：将发布任务登记到状态机（成功/失败），供重试/死信队列使用。"""
        try:
            from ..tools.publish_state import submit, done, failed
            from ..memory.store import get_business

            mid = int((get_business() or {}).get("merchant_id", 0) or 0)
            for p in platforms:
                tid = submit(mid, p, str(content.get("title", "")))
                (done if ok else failed)(tid)
        except Exception:
            pass

    def _connector_url(self, platform: str) -> str | None:
        if platform in ("官网博客", "WordPress") and os.getenv("MEDIA_WORDPRESS_URL"):
            return os.getenv("MEDIA_WORDPRESS_URL")
        key = "MEDIA_" + re.sub(r"\W", "_", platform).upper() + "_URL"
        return os.getenv(key) or os.getenv("MEDIA_API_URL")

    def _publish_real(self, content: Dict[str, Any], platforms: List[str]) -> Dict[str, Any]:
        out: List[str] = []
        blocked: List[str] = []
        px = ProxyPool().proxies()
        for p in platforms:
            url = self._connector_url(p)
            if not url:
                blocked.append(p)
                continue
            try:
                if p in _CONNECTORS:
                    ok = _CONNECTORS[p](url, content)
                else:
                    headers = self._connector_headers(p)
                    requests.post(url, json={"platform": p, **content}, timeout=15,
                                  headers=headers or None, proxies=px or None)
                    ok = True
            except Exception:
                ok = False
            (out if ok else blocked).append(p)
        return {
            "published_to": out,
            "blocked": blocked,
            "mock": False,
            "real": True,
            "trace": issue_trace(content),
        }

    def _connector_headers(self, platform: str) -> Dict[str, str]:
        """B4：支持每平台鉴权令牌 MEDIA_<平台>_TOKEN（Bearer），缺省无。"""
        token = os.getenv("MEDIA_" + re.sub(r"\W", "_", platform).upper() + "_TOKEN")
        return {"Authorization": f"Bearer {token}"} if token else {}

    def sync_seo(self, content: Dict[str, Any]) -> Dict[str, Any]:
        """官媒+官网 SEO 联动（P4-6，模块四）：将 GEO 内容同步至官网 SEO 端点。"""
        url = os.getenv("SEO_ENDPOINT")
        if not url:
            return {"synced": False, "mock": True, "note": "配置 SEO_ENDPOINT 后真实同步"}
        try:
            requests.post(url, json=content, timeout=15)
            return {"synced": True, "mock": False, "endpoint": url}
        except Exception:
            return {"synced": False, "mock": False, "error": "sync_failed"}


class PaidMediaPublisher(IntegrationAdapter):
    """媒体资源付费发稿（外部集成⑤）：向付费媒体分发接口投稿，真实优先、失败回退 Mock。"""

    def _real_configured(self) -> bool:
        return bool(os.getenv("PAID_MEDIA_URL"))

    def publish_paid(self, content: Dict[str, Any], media: str = "综合媒体") -> Dict[str, Any]:
        if self._use_real():
            try:
                requests.post(os.getenv("PAID_MEDIA_URL"), json={"media": media, **content}, timeout=15)
                return {"media": media, "status": "published", "mock": False}
            except Exception:
                pass
        return {
            "media": media,
            "status": "queued",
            "mock": True,
            "note": "付费发稿已排队（真实接口待配置 PAID_MEDIA_URL）",
        }


# ---------------- B4：主流平台真实连接器（开放接口 / 网关 webhook） ----------------
def _generic_connector(url: str, content: Dict[str, Any]) -> bool:
    """通用真实发布连接器：POST 到平台开放接口/网关，支持 Bearer 令牌。"""
    import requests

    token = os.getenv("MEDIA_API_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    px = ProxyPool().proxies()
    r = requests.post(url, json=content, timeout=15, headers=headers or None, proxies=px or None)
    return r.status_code < 400


# 自动注册常见平台连接器；真实启用需在环境变量注入对应 MEDIA_<平台>_URL（及 _TOKEN）
for _plat in ("抖音", "小红书", "知乎", "视频号", "微信公众号", "官网博客"):
    if _plat not in _CONNECTORS:
        _CONNECTORS[_plat] = _generic_connector
