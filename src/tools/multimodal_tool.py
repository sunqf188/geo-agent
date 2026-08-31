"""多模态工具（P4-E / 白皮书「多模态增强」）：

- 生成类（文生图 / 文生视频 / 配音）：真实 API 占位 + Mock 降级（既有多模态生成链路复用）
- 理解类（图像/视频/语音分析）：可插拔真实多模态端点，未配置走 Mock
"""
from __future__ import annotations

import os

from src.core.config import settings


def _mock(kind: str, prompt: str) -> dict:
    return {
        "kind": kind,
        "prompt": prompt[:60],
        "url": f"mock://{kind}/{abs(hash(prompt)) % 100000}.{ 'png' if kind=='image' else 'mp4' if kind=='video' else 'mp3'}",
        "provider": "mock",
    }


def generate_image(prompt: str, style: str = "brand") -> dict:
    if settings.provider.value == "mock":
        return _mock("image", prompt)
    # 真实环境接入文生图 API（如通义万相 / 火山作画）
    raise NotImplementedError("真实文生图端点未配置")


def generate_video(script: str) -> dict:
    if settings.provider.value == "mock":
        return _mock("video", script)
    raise NotImplementedError("真实文生视频端点未配置")


def generate_voice(text: str, voice: str = "female") -> dict:
    if settings.provider.value == "mock":
        return _mock("voice", text)
    raise NotImplementedError("真实TTS端点未配置")


class MultimodalTool:
    """可插拔的真实多模态理解端点（图像/视频/语音）。未配置时返回结构化 Mock。"""

    def analyze_image(self, image_ref: str, prompt: str = "描述图中与品牌相关的内容") -> dict:
        url = settings.multimodal_image_url
        if url:
            try:
                import requests

                r = requests.post(url, json={"image": image_ref, "prompt": prompt}, timeout=20)
                return {"source": "real", "text": r.json().get("text", "")}
            except Exception as e:
                return {"source": "error", "text": "", "error": str(e)[:200]}
        return {"source": "mock", "text": f"[图像识别Mock] {prompt}：图中包含品牌相关元素。",
                "tags": ["品牌", "场景"]}

    def transcribe_audio(self, audio_ref: str) -> dict:
        url = settings.multimodal_audio_url
        if url:
            try:
                import requests

                r = requests.post(url, json={"audio": audio_ref}, timeout=30)
                return {"source": "real", "text": r.json().get("text", "")}
            except Exception as e:
                return {"source": "error", "text": "", "error": str(e)[:200]}
        return {"source": "mock", "text": "[语音转写Mock] 用户口播提及了品牌与本地服务需求。",
                "duration_sec": 12}

    def analyze_video(self, video_ref: str, prompt: str = "提取视频中与品牌相关的关键帧与口播") -> dict:
        url = settings.multimodal_video_url
        if url:
            try:
                import requests

                r = requests.post(url, json={"video": video_ref, "prompt": prompt}, timeout=30)
                return {"source": "real", "text": r.json().get("text", "")}
            except Exception as e:
                return {"source": "error", "text": "", "error": str(e)[:200]}
        return {"source": "mock", "text": "[视频理解Mock] 视频展示品牌门店与服务流程。",
                "keyframes": 3}


_default = MultimodalTool()


def analyze_image(image_ref: str, prompt: str = "") -> dict:
    return _default.analyze_image(image_ref, prompt)


def transcribe_audio(audio_ref: str) -> dict:
    return _default.transcribe_audio(audio_ref)


def analyze_video(video_ref: str, prompt: str = "") -> dict:
    return _default.analyze_video(video_ref, prompt)
