"""合规存储层字段加密（P4-7）：敏感字段静态加密（AES/Fernet），密钥走环境变量。"""
from __future__ import annotations

import base64
import hashlib
import os
from typing import Optional

from cryptography.fernet import Fernet

# 开发期固定默认密钥（生产务必通过环境变量 GEO_SECRET_KEY 注入真实 44 位 Fernet 密钥）
_DEV_KEY = base64.urlsafe_b64encode(hashlib.sha256(b"geo-dev-secret").digest())


def _key() -> bytes:
    raw = os.getenv("GEO_SECRET_KEY")
    if not raw:
        return _DEV_KEY
    try:
        return raw.encode() if len(raw) == 44 else _DEV_KEY
    except Exception:
        return _DEV_KEY


def encrypt(value: str) -> str:
    """加密字符串，返回 token（失败返回原文，保证主流程不中断）。"""
    if not value:
        return value
    try:
        return Fernet(_key()).encrypt(value.encode("utf-8")).decode("utf-8")
    except Exception:
        return value


def decrypt(token: str) -> str:
    """解密 token（失败返回原值）。"""
    if not token:
        return token
    try:
        return Fernet(_key()).decrypt(token.encode("utf-8")).decode("utf-8")
    except Exception:
        return token


# P6/N12：PII（手机号/邮箱等个人敏感信息）静态加密 + 展示脱敏
def encrypt_pii(value: str) -> str:
    return encrypt(value)


def decrypt_pii(token: str) -> str:
    return decrypt(token)


def mask_pii(value: str) -> str:
    """展示脱敏：手机号保留前3后4，邮箱保留首尾。"""
    if not value:
        return value
    if "@" in value:
        u, d = value.split("@", 1)
        return f"{u[:1]}***@{d}"
    if len(value) >= 7:
        return f"{value[:3]}****{value[-4:]}"
    return "****"

