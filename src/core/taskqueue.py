"""双车道优先级任务队列（用户指令高优 + 自动任务低优）。

内存队列仅作为运行期调度缓冲；任务持久化于 instruction_tasks 表，进程重启可重建。
"""
from __future__ import annotations

from collections import deque


class AgentTaskQueue:
    """每个模块子 Agent 一个队列：高优车道（用户指令）优先于低优车道（自动任务）。"""

    def __init__(self) -> None:
        self._priority: deque = deque()
        self._auto: deque = deque()

    def enqueue_priority(self, item) -> None:
        self._priority.append(item)

    def enqueue_auto(self, item) -> None:
        self._auto.append(item)

    def pop(self):
        """返回 (item, is_priority)；空时返回 (None, False)。高优优先。"""
        if self._priority:
            return self._priority.popleft(), True
        if self._auto:
            return self._auto.popleft(), False
        return None, False

    def __len__(self) -> int:
        return len(self._priority) + len(self._auto)

    def empty(self) -> bool:
        return not self._priority and not self._auto
