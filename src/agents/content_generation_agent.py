"""子 Agent 2：内容生成 Agent。

基于关键词 + RAG 私有知识库，生成适配多平台的 AI 友好型内容。"""
from __future__ import annotations

import json
import re

from ..core.graph.state import GeoState, ContentItem
from ..core.llm.factory import get_llm
from ..core.rag.retriever import build_context
from .base_agent import BaseAgent


class ContentGenerationAgent(BaseAgent):
    name = "content_generation"

    def run(self, state: GeoState) -> GeoState:
        llm = get_llm()
        biz = state.get("business") or {}
        keywords = state.get("keywords", [])
        kw_text = "、".join(k.get("term", "") for k in keywords) or "（无关键词，使用通用词）"
        rag_ctx = build_context(f"{biz.get('name','')} {biz.get('industry','')} {kw_text}")

        system = (
            "你是一名 GEO 内容生成专家，需基于商家私有知识库产出原创、合规、"
            "对 AI 搜索引擎友好的多平台营销内容。###TASK:content_generation###"
        )
        # P3/K Prompt 工程模板库：按行业注入稳定模板前缀
        from ..core.prompt_library import get_template

        fmt = state.get("format", "文章")
        format_hint = (
            "短视频脚本" if fmt == "短视频脚本" else
            "落地页文案" if fmt == "落地页" else
            "社交媒体帖子" if fmt == "社媒帖" else "长文/文章"
        )
        system = get_template(biz.get("industry", ""), "") + f" 本次请产出【{format_hint}】格式。" + " " + system
        # P6/N5：按格式给出结构化产出要求
        if fmt == "短视频脚本":
            fmt_req = ("每条为短视频脚本，body 需含『分镜/台词/字幕/时长』结构化字段，"
                       "例如：分镜1[时长5s] 台词：… 字幕：…")
        elif fmt == "软文":
            fmt_req = "每条为软文，按目标平台风格（公众号深度/百家号资讯/知乎专业）撰写，自然植入关键词。"
        else:
            fmt_req = "每条适配对应平台语调与字数。"
        user = (
            f"商家:{biz.get('name','')} 行业:{biz.get('industry','')} 城市:{biz.get('city','')}\n"
            f"目标关键词:{kw_text}\n\n私有知识库参考:\n{rag_ctx}\n\n"
            f"{fmt_req}\n请产出 4 条内容，覆盖 小红书/抖音/知乎/朋友圈，"
            "仅返回 JSON 数组，字段: platform, title, body。"
        )

        # 质量门禁：生成后诊断，低于阈值则带建议重写（对应参考架构的验证/返工闭环）
        from src.tools.geo_diagnostic import score_text

        items = self._parse(llm.chat(system, user, task="content_generation"))
        iterations = 0
        suggestions: list = []
        for _ in range(2):
            combined = "\n".join(f"{c.get('title', '')}: {c.get('body', '')}" for c in items)
            res = score_text(combined)
            if res["passed"]:
                break
            iterations += 1
            suggestions = res["suggestions"]
            retry_user = user + f"\n\n[质量门禁] 当前GEO评分{res['score']}未达标，请按建议改进：{suggestions}"
            items = self._parse(llm.chat(system, retry_user, task="content_generation"))
        state["quality_gate"] = {
            "score": res["score"],
            "passed": res["passed"],
            "iterations": iterations,
            "suggestions": suggestions,
        }

        # 合规风控：敏感词过滤 + 脱敏
        from src.services.compliance import check_compliance, sanitize

        clean = []
        blocked = 0
        for it in items:
            body = it.get("body", "")
            cres = check_compliance(body)
            if cres["ok"]:
                clean.append(it)
            elif cres["issues"]:
                it["body"] = sanitize(body)
                clean.append(it)
            else:
                blocked += 1
        state["contents"] = clean
        # P9-E 大小模型协同：内容产出后用「格式校验」小模型任务做结构/红线初筛（模块级独立小模型）
        from ..services.small_tasks import validate_format

        combined_text = "\n".join(f"{c.get('title', '')}: {c.get('body', '')}" for c in clean)
        state["format_check"] = validate_format(combined_text, module_key="content_production")
        # G5 审核层（抗幻觉/E-E-A-T）：深度内容产出后用大模型做事实性复核闸门
        from ..services.review import review_factual

        state["eeat_review"] = review_factual(combined_text, module_key="content_production")
        self._log(
            state,
            f"基于知识库生成 {len(clean)} 条内容（拦截 {blocked} 条，GEO评分 {state['quality_gate']['score']}）",
        )
        # P4-1 标题黄金组合生成器：按 地域词+核心词+价值点 建议标题
        from ..tools.title_tool import generate_title

        state["suggested_titles"] = [
            generate_title(biz.get("industry", ""), "", "优质", biz.get("city", ""))
        ]
        # P4-5 多格式内容适配：记录本次生成格式（文章/短视频脚本/落地页/社媒帖）
        state["generated_format"] = state.get("format", "文章")
        return state

    @staticmethod
    def _parse(raw: str) -> list[ContentItem]:
        try:
            m = re.search(r"\[.*\]", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return [ContentItem(**d) for d in data]
        except Exception:
            return []
