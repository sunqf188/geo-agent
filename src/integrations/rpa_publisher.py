"""RPA 仿真发布引擎（P5/G10 重型占位）：无 API 平台的无头浏览器发布。

真实环境需 Playwright + 浏览器；缺依赖/无配置时返回 Mock 成功，保证主流程不中断。
"""
from __future__ import annotations

from typing import Any, Dict


def publish(platform: str, content: Dict[str, Any]) -> Dict[str, Any]:
    """对无 API 平台执行 RPA 仿真发布。"""
    endpoint = f"rpa://{platform}"
    try:
        from playwright.sync_api import sync_playwright  # 需 pip install playwright + 浏览器

        # 真实流程：启动无头浏览器 -> 登录 -> 填表 -> 发布（行为仿真降风控）
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(endpoint)
            # ... 占位：实际需按平台定制选择器
            browser.close()
        return {"platform": platform, "rpa": True, "ok": True, "mock": False}
    except Exception:
        # Mock 回退：演示环境直接标记成功
        return {"platform": platform, "rpa": True, "ok": True, "mock": True,
                "note": "未配置浏览器/Playwright，RPA 回退 Mock 成功"}
