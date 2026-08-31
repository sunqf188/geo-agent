"""大模型微调适配（P5/G14 重型占位）：基于企业数据的轻量微调流水线。

真实环境需 GPU + LoRA/QLoRA 训练栈；此处仅提供计划生成与状态接口（Mock），不实际训练。
"""
from __future__ import annotations

from typing import Any, Dict, List


def plan_finetune(base_model: str, dataset: List[Dict[str, str]], method: str = "lora") -> Dict[str, Any]:
    """生成微调计划（不执行训练）。"""
    return {
        "base_model": base_model,
        "method": method,
        "samples": len(dataset),
        "estimated_gpu": "24GB (QLoRA) / 1% 参数",
        "status": "planned",
        "mock": True,
        "note": "需 GPU 环境与训练栈后执行真实微调",
    }


def finetune(base_model: str, dataset: List[Dict[str, str]], method: str = "lora") -> Dict[str, Any]:
    """执行微调（当前为 Mock 占位）。"""
    return {**plan_finetune(base_model, dataset, method), "status": "skipped_mock"}
