"""RBAC 权限服务：四级角色 + 细粒度权限 + 登录态（生产级：HMAC 签名令牌 + 密码哈希）。

设计取舍：为保持「零额外依赖可跑」，令牌签名与密码哈希均使用标准库（hmac / hashlib.pbkdf2），
不引入 pyjwt / passlib。生产可平滑替换为 JWT + bcrypt，接口不变。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Dict, List, Optional

from ..core.config import settings

# 角色层级
ROLE_SUPER = "super_admin"
ROLE_OP = "platform_op"
ROLE_AGENT = "agent"
ROLE_MERCHANT = "merchant"
ROLES = [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT]

# 动作 -> 允许的角色
_PERMISSIONS: Dict[str, List[str]] = {
    "tenant:manage": [ROLE_SUPER, ROLE_OP],
    "merchant:manage": [ROLE_SUPER, ROLE_OP, ROLE_AGENT],
    "merchant:own": [ROLE_MERCHANT],
    "agent:manage": [ROLE_SUPER, ROLE_OP],
    "billing:manage": [ROLE_SUPER, ROLE_OP, ROLE_AGENT],
    "campaign:run": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "dashboard:view": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    # 模块级指令权限（6 大模块，用户指令下发入口）
    "module:knowledge_asset": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "module:insight_strategy": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "module:content_production": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "module:distribution": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "module:monitoring": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "module:optimization": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    # 用户管理
    "user:manage": [ROLE_SUPER, ROLE_OP],
    # 通知（短信/企业微信/站内信）
    "notify:send": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    # 合规与风控（P9-C）
    "compliance:scan": [ROLE_SUPER, ROLE_OP, ROLE_AGENT, ROLE_MERCHANT],
    "compliance:manage": [ROLE_SUPER, ROLE_OP, ROLE_AGENT],
    # 操作审计日志（P9-C3）
    "audit:view": [ROLE_SUPER, ROLE_OP, ROLE_AGENT],
}

_TOKEN_TTL = 60 * 60 * 24  # 1 天


def _secret() -> bytes:
    key = settings.secret_key
    if not key:
        key = os.environ.setdefault("_GEO_DEV_SECRET", secrets.token_hex(16))
        logging.getLogger(__name__).warning("rbac: 未配置 secret_key，使用临时开发密钥；生产环境请在 .env 设置")
    return key.encode("utf-8")


def _b64(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(s: str) -> bytes:
    import base64

    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"pbkdf2${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt, _ = stored.split("$", 2)
    except ValueError:
        return False
    if algo != "pbkdf2":
        return False
    return hash_password(password, salt) == stored


def create_token(username: str, role: str, tenant_id: Optional[str] = None) -> str:
    payload = json.dumps(
        {"u": username, "r": role, "t": tenant_id, "exp": int(time.time()) + _TOKEN_TTL}
    ).encode("utf-8")
    body = _b64(payload)
    sig = _b64(hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_token(token: str) -> Dict[str, str]:
    try:
        body, sig = token.split(".", 1)
    except ValueError:
        raise ValueError("令牌格式错误")
    expected = _b64(hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, sig):
        raise ValueError("令牌签名无效")
    try:
        payload = json.loads(_b64d(body).decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"令牌载荷损坏: {e}")
    if payload.get("exp", 0) < int(time.time()):
        raise ValueError("令牌已过期")
    return payload


def has_permission(role: str, action: str) -> bool:
    return role in _PERMISSIONS.get(action, [])


# 兼容层：内存用户（仅当数据库中无对应账号时回退，便于无 DB 的极简演示）
_USERS: Dict[str, str] = {"admin": hash_password("admin")}


def _db_session():
    from ..core.db.engine import SessionLocal, init_db
    from ..core.db.models import UserAccount

    init_db()
    return SessionLocal, UserAccount


def register_user(username: str, password: str, role: str = ROLE_MERCHANT) -> None:
    if role not in ROLES:
        raise ValueError(f"非法角色: {role}")
    _USERS[username] = hash_password(password)
    # 同步落库（若可用）
    try:
        SessionLocal, UserAccount = _db_session()
        with SessionLocal() as s:
            if not s.query(UserAccount).filter_by(username=username).first():
                s.add(UserAccount(username=username, password=hash_password(password), role=role))
                s.commit()
    except Exception:  # pragma: no cover
        pass


def change_password(username: str, old_password: str, new_password: str) -> None:
    """修改密码（首次强制改密 / 自助）。成功后清除 must_change_pwd 标记。"""
    SessionLocal, UserAccount = _db_session()
    with SessionLocal() as s:
        u = s.query(UserAccount).filter_by(username=username).first()
        if not u or not verify_password(old_password, u.password):
            raise ValueError("原密码错误")
        u.password = hash_password(new_password)
        u.must_change_pwd = False
        s.commit()
    _USERS[username] = hash_password(new_password)


def login(username: str, password: str, role: Optional[str] = None) -> str:
    """登录并返回令牌（兼容旧调用，优先查数据库）。"""
    try:
        SessionLocal, UserAccount = _db_session()
        with SessionLocal() as s:
            u = s.query(UserAccount).filter_by(username=username).first()
            if u is not None and verify_password(password, u.password) and u.is_active:
                role = role or u.role
                return create_token(u.username, role)
    except Exception:  # pragma: no cover
        pass
    stored = _USERS.get(username)
    if stored and verify_password(password, stored):
        actual_role = role or (ROLE_SUPER if username == "admin" else ROLE_MERCHANT)
        return create_token(username, actual_role)
    raise ValueError("用户名或密码错误")


def login_full(username: str, password: str, role: Optional[str] = None) -> Dict[str, object]:
    """登录详情：返回 {token, must_change_password, role}。
    当 must_change_password=True 时不发令牌，须先调用 change_password 再二次登录。
    """
    try:
        SessionLocal, UserAccount = _db_session()
        with SessionLocal() as s:
            u = s.query(UserAccount).filter_by(username=username).first()
            if u is not None and verify_password(password, u.password) and u.is_active:
                if getattr(u, "must_change_pwd", False):
                    return {"token": None, "must_change_password": True, "role": u.role}
                role = role or u.role
                return {"token": create_token(u.username, role), "must_change_password": False, "role": role}
    except Exception:  # pragma: no cover
        pass
    stored = _USERS.get(username)
    if stored and verify_password(password, stored):
        actual_role = role or (ROLE_SUPER if username == "admin" else ROLE_MERCHANT)
        return {"token": create_token(username, actual_role), "must_change_password": False, "role": actual_role}
    raise ValueError("用户名或密码错误")


def seed_default_admin() -> None:
    """种子初始超级管理员 Admin / 123456789，首次登录强制改密。"""
    try:
        SessionLocal, UserAccount = _db_session()
        with SessionLocal() as s:
            if not s.query(UserAccount).filter_by(username="Admin").first():
                s.add(
                    UserAccount(
                        username="Admin",
                        password=hash_password("123456789"),
                        role=ROLE_SUPER,
                        must_change_pwd=True,
                    )
                )
                s.commit()
        _USERS["Admin"] = hash_password("123456789")
    except Exception as e:  # pragma: no cover
        logging.getLogger(__name__).warning("种子管理员失败: %s", e)
