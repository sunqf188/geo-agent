"""数据库引擎与基座（轻量持久化：SQLite + Chroma，业务表带 tenant_id 多租户字段）。

多租户隔离策略（按既定规划）：当前仅打 tenant_id 标记，不强制行级隔离；后续可平滑升级为
MySQL/MongoDB + 强制隔离，模型层已预留字段。
"""
from __future__ import annotations

import logging
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

logger = logging.getLogger(__name__)

DB_PATH = os.getenv("GEO_DB", "./.geo.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, future=True, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@__import__("sqlalchemy").event.listens_for(engine, "connect")
def _fk_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

_initialized = False


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    global _initialized
    if _initialized:
        return
    # 导入模型以确保注册到 Base.metadata
    from . import models  # noqa: F401

    Base.metadata.create_all(engine)
    _ensure_columns()
    _initialized = True
    logger.info("数据库表已初始化: %s", DB_PATH)


def _ensure_columns() -> None:
    """兼容旧库：create_all 不会给已有表加列，这里补齐新增列（演示/升级用）。"""
    try:
        with engine.connect() as conn:
            cols = [r[1] for r in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
            if "must_change_pwd" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN must_change_pwd BOOLEAN DEFAULT 0"))
                conn.commit()
            dcols = [r[1] for r in conn.execute(text("PRAGMA table_info(distribution_tasks)")).fetchall()]
            if "error" not in dcols:
                conn.execute(text("ALTER TABLE distribution_tasks ADD COLUMN error TEXT DEFAULT ''"))
                conn.commit()
            fcols = [r[1] for r in conn.execute(text("PRAGMA table_info(faq_items)")).fetchall()]
            if "category" not in fcols:
                conn.execute(text("ALTER TABLE faq_items ADD COLUMN category TEXT DEFAULT ''"))
                conn.commit()
    except Exception as e:  # pragma: no cover
        logger.warning("补齐用户表列失败(可忽略): %s", e)


def get_session():
    """请求级会话上下文管理器。"""
    init_db()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# 模块加载即确保表结构存在（轻量 SQLite，开发期可接受）
try:
    init_db()
except Exception as e:  # pragma: no cover - 允许无写权限环境延迟初始化
    logger.warning("数据库初始化失败（将延迟到首次写入）: %s", e)
