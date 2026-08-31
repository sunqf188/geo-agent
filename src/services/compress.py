"""P2-B / 白皮书 5.1：工具输出预处理与上下文压缩。

目标：在把工具结果 / 长上下文喂给 LLM 之前，先做截断与摘要，降低 token 消耗。
- estimate_tokens：粗略 token 估算（中文按 ~1.6 字/token，英文按 ~4 字符/token）
- preprocess_tool_output：工具输出预处理（去噪 + 截断）
- compress_messages：对话历史压缩（保留首尾，压缩中间）
"""
from __future__ import annotations

from typing import Any, Dict, List

import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    cjk = sum(1 for c in text if "一" <= c <= "鿿")
    other = len(text) - cjk
    return int(cjk / 1.6 + other / 4) + 1


def preprocess_tool_output(raw: Any, max_chars: int | None = None) -> str:
    """工具输出预处理：转字符串、去首尾空白、超长截断（保留头尾）。"""
    from ..core.config import settings

    limit = max_chars if max_chars is not None else settings.tool_output_max_chars
    if not isinstance(raw, str):
        try:
            raw = str(raw)
        except Exception:
            raw = ""
    raw = raw.strip()
    if len(raw) <= limit:
        return raw
    head = int(limit * 0.7)
    tail = limit - head
    return raw[:head] + "\n...[已截断]...\n" + raw[-tail:]


def compress_messages(messages: List[Dict[str, str]], budget_tokens: int = 4000) -> List[Dict[str, str]]:
    """对话历史压缩：在不超过 budget_tokens 前提下，优先保留 system + 最后一轮，
    中间轮次从最旧开始丢弃；若仍超预算，则对最旧保留项做截断摘要。"""
    if not messages:
        return messages

    def _tok(ms: List[Dict[str, str]]) -> int:
        return sum(estimate_tokens(m.get("content", "")) for m in ms)

    kept = list(messages)
    # 系统消息始终保留
    sys_msgs = [m for m in kept if m.get("role") == "system"]
    rest = [m for m in kept if m.get("role") != "system"]
    # 从最旧的非系统消息开始丢弃，直到满足预算
    while rest and _tok(sys_msgs + rest) > budget_tokens:
        rest.pop(0)
    result = sys_msgs + rest
    if _tok(result) > budget_tokens and result:
        # 仍超预算：截断最旧的一条（非系统）内容
        for i, m in enumerate(result):
            if m.get("role") != "system":
                content = m.get("content", "")
                if estimate_tokens(content) > 200:
                    result[i] = {**m, "content": preprocess_tool_output(content, 200)}
                break
    return result
