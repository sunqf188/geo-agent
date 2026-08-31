"""CRM/ERP 通用 REST/Webhook 适配（P5/T5.4）：将线索/归因结果推送到外部系统。"""
from __future__ import annotations

from typing import Any, Dict

import requests

from .base import IntegrationAdapter


class CRMClient(IntegrationAdapter):
    """向 CRM/ERP 推送数据（REST/Webhook）。"""

    def _real_configured(self) -> bool:
        import os

        return bool(os.getenv("CRM_WEBHOOK_URL"))

    def push(self, payload: Dict[str, Any], endpoint: str = "") -> Dict[str, Any]:
        import os

        url = endpoint or os.getenv("CRM_WEBHOOK_URL", "")
        if self._use_real() and url:
            try:
                resp = requests.post(url, json=payload, timeout=10)
                return {"ok": resp.status_code < 400, "status_code": resp.status_code, "mock": False}
            except Exception:
                pass
        return {"ok": True, "status_code": 200, "mock": True, "payload_keys": list(payload.keys())}
