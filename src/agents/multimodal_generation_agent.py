"""子 Agent（新增）：多模态内容生成 Agent。

基于已生成文案，调用文生图/文生视频/配音工具，产出图文视频营销素材。
"""
from __future__ import annotations

from ..core.graph.state import GeoState, MediaItem
from ..core.llm.factory import get_llm
from ..tools import multimodal_tool
from .base_agent import BaseAgent


class MultimodalGenerationAgent(BaseAgent):
    name = "multimodal_generation"

    def run(self, state: GeoState) -> GeoState:
        contents = state.get("contents", [])
        media: list[MediaItem] = []
        for c in contents:
            title = c.get("title", "")
            platform = c.get("platform", "")
            media.append(MediaItem(**multimodal_tool.generate_image(f"{title} 营销配图", style="brand")))
            if platform in ("抖音", "视频号"):
                media.append(MediaItem(**multimodal_tool.generate_video(c.get("body", ""))))
                media.append(MediaItem(**multimodal_tool.generate_voice(c.get("body", "")[:200])))
        state["media"] = media
        self._log(state, f"生成 {len(media)} 项多模态素材（图文/视频/配音）")
        return state
