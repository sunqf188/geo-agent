"""通知通道适配器（P9-A5）：短信(EasySMS 思路) / 企业微信。

零外部依赖可跑：未配置 API Key / Webhook 时降级为日志，不阻断业务。
真实接入时在对应分支补全 HTTP 调用即可（与现有 Mock 降级并存）。
"""
from __future__ import annotations

import logging
import os
from typing import Dict

_logger = logging.getLogger(__name__)


def send_sms(phone: str, content: str) -> Dict:
    key = os.environ.get("SMS_API_KEY", "")
    if not key:
        _logger.info("[notify:sms->%s] %s (降级: 未配置 SMS_API_KEY)", phone, content)
        return {"channel": "sms", "delivered": False, "degraded": True}
    # TODO: 对接 EasySMS / 阿里云短信等真实接口（key 经环境变量注入）
    _logger.info("[notify:sms->%s] 已投递(占位)", phone)
    return {"channel": "sms", "delivered": True}


def send_wecom(webhook: str, content: str) -> Dict:
    if not webhook:
        _logger.info("[notify:wecom] %s (降级: 未配置 WECOM_WEBHOOK)", content)
        return {"channel": "wecom", "delivered": False, "degraded": True}
    # TODO: POST webhook 推送真实企微消息
    _logger.info("[notify:wecom] 已投递(占位)")
    return {"channel": "wecom", "delivered": True}
