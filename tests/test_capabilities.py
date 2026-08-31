"""Agent 能力矩阵 测试。"""
from __future__ import annotations

from src.agents.capabilities import (
    ROLE_MONITOR,
    ROLE_RESEARCHER,
    ROLE_WRITER,
    caps_of,
)


def test_roles():
    assert "webfetch" in ROLE_RESEARCHER
    assert "write" in ROLE_WRITER
    assert "bash" in ROLE_MONITOR


def test_caps_of_agents():
    assert set(caps_of("content_generation")) >= {"read", "write"}
    assert "webfetch" in caps_of("geo_optimization")
    assert "bash" in caps_of("attribution")
