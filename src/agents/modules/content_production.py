"""内容生产模块：生成适配多平台的文稿/多模态素材，并按平台调性改写。"""
from __future__ import annotations

from .base import ModuleAgent


class ContentProductionModule(ModuleAgent):
    module_key = "content_production"
    display_name = "内容生产"
    description = "生成面向 AI 问答与搜索引擎的优质内容，输出图文/多模态素材并按平台调性适配。"
    action_map = {
        "create_content": ["content_generation"],
        "create_multimodal": ["content_generation", "multimodal_generation"],
        "adapt_platforms": ["geo_marketing"],
        "rewrite_hot": ["hot_rewrite"],
        "format_platform": [],
        # G5：小模型轻量管道——模板化批量生成（与大模型深度创作 create_content 并存，实现大小模型双路径）
        "batch_generate": [],
        # G6：小模型脏活——SEO 基础标签 / 多语言翻译 / 长文摘要
        "generate_seo_tags": [],
        "translate_content": [],
        "summarize_content": [],
    }
    default_agents = ["content_generation", "multimodal_generation", "geo_marketing"]

    def run_instruction(self, instruction: Dict[str, Any]) -> Dict[str, Any]:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        if action == "format_platform":
            from ...tools.content_format import format_for_platform

            payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
            res = format_for_platform(
                payload.get("platform", "小红书"),
                payload.get("content", ""),
                extra=payload.get("extra"),
            )
            return {"module": self.module_key, "action": action, "result": res}
        if action == "batch_generate":
            # 小模型（generation 角色）批量模板化生成；无真实小模型自动回退模板填充
            from ...services.small_tasks import batch_generate

            payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
            res = batch_generate(payload, module_key=self.module_key)
            return {"module": self.module_key, "action": action, "result": res, "source": res.get("source")}
        if action == "generate_seo_tags":
            from ...services.small_tasks import generate_seo_tags

            payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
            res = generate_seo_tags(payload.get("text", ""), module_key=self.module_key)
            return {"module": self.module_key, "action": action, "result": res, "source": res.get("source")}
        if action == "translate_content":
            from ...services.small_tasks import translate

            payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
            res = translate(payload.get("text", ""), target_lang=payload.get("target_lang", "en"),
                            module_key=self.module_key)
            return {"module": self.module_key, "action": action, "result": res, "source": res.get("source")}
        if action == "summarize_content":
            from ...services.small_tasks import summarize

            payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
            res = summarize(payload.get("text", ""), module_key=self.module_key,
                            max_chars=int(payload.get("max_chars", 800)))
            return {"module": self.module_key, "action": action, "result": res, "source": res.get("source")}
        return super().run_instruction(instruction)
