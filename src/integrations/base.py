"""外部集成适配基类：统一 mock/真实 双模切换，真实失败自动回退 mock，保证主流程不中断。"""
from __future__ import annotations

import os
from typing import Any, Dict, List


class IntegrationAdapter:
    def __init__(self, mode: str = "auto"):
        # auto: 有真实配置则真实，否则 mock；force_real/force_mock 强制
        self.mode = mode

    def _use_real(self) -> bool:
        if self.mode == "force_mock":
            return False
        if self.mode == "force_real":
            return True
        return bool(self._real_configured())

    def _real_configured(self) -> bool:
        return False
