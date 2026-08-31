"""P4-E / 白皮书「多模态增强」：OCR 工具（PaddleOCR / 云端 OCR / Mock 兜底）。

用于把图片/扫描件中的文字抽取为文本，再进入 RAG（loader 集成），
从而让「图文中品牌信息」也能被 AI 引擎检索与引用。
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ..core.config import settings


class OCRTool:
    def ocr(self, image_ref: str) -> Dict[str, Any]:
        # 1) 云端 OCR 端点（配置时优先）
        url = settings.ocr_url
        if url:
            try:
                import requests

                r = requests.post(url, json={"image": image_ref}, timeout=20)
                return {"source": "real", "text": r.json().get("text", "")}
            except Exception as e:
                return {"source": "error", "text": "", "error": str(e)[:200]}
        # 2) 本地 PaddleOCR（可选依赖）
        try:
            from paddleocr import PaddleOCR  # type: ignore

            ocr = PaddleOCR(use_angle_cls=True, lang="ch")
            res = ocr.ocr(image_ref, cls=True)
            lines = [line[1][0] for block in res for line in block]
            return {"source": "paddle", "text": "\n".join(lines)}
        except Exception:
            pass
        # 3) Mock 兜底
        return {"source": "mock", "text": "[OCR Mock] 图片中的品牌与门店文字（示意）。"}


_default = OCRTool()


def ocr(image_ref: str) -> Dict[str, Any]:
    return _default.ocr(image_ref)
