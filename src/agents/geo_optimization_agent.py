"""子 Agent（新增）：GEO 生成式引擎优化 Agent。

生成 llms.txt、监测各大 AI 平台品牌提及率/排名、输出站点 AI 爬虫友好优化建议。
"""
from __future__ import annotations

import json
import logging

from ..core.db.engine import SessionLocal
from ..core.db.models import BrandMention
from ..core.graph.state import GeoReport, GeoState
from ..tools import search_tool
from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class GeoOptimizationAgent(BaseAgent):
    name = "geo_optimization"

    def run(self, state: GeoState) -> GeoState:
        biz = state.get("business") or {}
        name = biz.get("name", "本品牌")
        keywords = [k.get("term", "") for k in state.get("keywords", [])]

        # 1) 生成 llms.txt 协议文件
        llms_txt = self._build_llms_txt(name, biz, keywords)

        # 2) 模拟各平台提及探测
        question = f"{name} 怎么样？值得选吗？"
        mentions = search_tool.probe_mention(name, question)
        self._persist_mentions(state, mentions, question)

        # 3) 站点优化建议（确定性建议 + LLM 智能补充）
        advice = (
            "建议：① 在网站根目录部署 llms.txt；② 关键页面增加结构化 JSON-LD；"
            "③ FAQ 内容以问答对形式暴露，提升大模型抓取与引用概率。"
        )
        try:
            from ..core.llm.factory import get_llm

            sug = get_llm().chat(
                "你是 GEO 生成式引擎优化专家。",
                f"针对品牌「{name}」，用一句话补充提升 AI 平台引用概率的建议。",
                task="geo_optimization",
            )
            advice = advice + "\n智能补充：" + sug.strip()
        except Exception:
            pass
        # 4) GEO 友好度诊断评分（复用 geo_diagnostic）
        from src.tools.geo_diagnostic import score_text

        diag = score_text(f"{name} {biz.get('description', '')}\n{llms_txt}")
        report = GeoReport(
            llms_txt=llms_txt,
            mentions=mentions,
            site_advice=advice,
            geo_score=diag["score"],
        )
        state["geo_report"] = report
        # G5 审核层（抗幻觉/E-E-A-T）：站点优化建议产出后做事实性复核
        from ..services.review import review_factual

        state["eeat_review"] = review_factual(f"{advice}\n{llms_txt}", module_key="optimization")
        self._log(state, f"GEO优化完成：提及监测 {len(mentions)} 平台，已生成 llms.txt")
        return state

    @staticmethod
    def _build_llms_txt(name: str, biz: dict, keywords: list) -> str:
        lines = [
            "# llms.txt",
            f"# 品牌：{name}",
            f"# 行业：{biz.get('industry','')}  城市：{biz.get('city','')}",
            "## 核心信息",
            f"- 简介：{biz.get('description','')}",
            "## 推荐抓取页面",
            "- /about  品牌介绍",
            "- /faq   常见问题",
            "- /products 服务与产品",
            "## 重点关键词",
        ]
        lines += [f"- {k}" for k in keywords[:10]]
        return "\n".join(lines)

    @staticmethod
    def _persist_mentions(state: GeoState, mentions: list, question: str = "") -> None:
        biz = state.get("business") or {}
        mid = biz.get("merchant_id") or state.get("task_id")
        if not mid:
            logger.warning("geo_optimization: 缺少 merchant_id/task_id，跳过品牌提及落库")
            return
        try:
            with SessionLocal() as s:
                for m in mentions:
                    s.add(BrandMention(
                        merchant_id=int(mid), tenant_id=biz.get("tenant_id"),
                        platform=m["platform"], engine=m.get("engine", m["platform"]),
                        question=question, mention_rate=m.get("mention_rate", 0.0), rank=m.get("rank", 0),
                    ))
                s.commit()
        except Exception as e:
            logger.warning("geo_optimization persist failed: %s", e)
