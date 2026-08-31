"""A/B 测试服务：多套素材/策略分流，统计转化并推荐优胜方案（轻量实现）。"""
from __future__ import annotations

import uuid
from typing import Dict, List

from src.core.db.engine import SessionLocal
from src.core.db.models import DashboardMetric


def create_experiment(name: str, variants: List[str]) -> str:
    exp_id = str(uuid.uuid4())[:8]
    # 真实环境需持久化实验定义；此处以内存注册表演示
    _EXPERIMENTS[exp_id] = {"name": name, "variants": variants, "stats": {v: 0 for v in variants}}
    return exp_id


def record_conversion(exp_id: str, variant: str, value: int = 1) -> None:
    if exp_id in _EXPERIMENTS and variant in _EXPERIMENTS[exp_id]["stats"]:
        _EXPERIMENTS[exp_id]["stats"][variant] += value


def pick_winner(exp_id: str) -> Dict[str, Any]:
    if exp_id not in _EXPERIMENTS:
        return {"error": "实验不存在"}
    stats = _EXPERIMENTS[exp_id]["stats"]
    winner = max(stats, key=stats.get)
    return {"experiment": exp_id, "winner": winner, "stats": stats}


_EXPERIMENTS: Dict[str, Dict] = {}
