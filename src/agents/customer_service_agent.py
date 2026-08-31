"""子 Agent 4：智能客服应答 Agent（P5/G15 深化：对话式智能助手 + 50+ 指令映射）。

7x24 自动回复用户咨询，基于 RAG 给出专业回答并识别高意向线索；
支持自然语言指令通过函数调用映射到各模块 API（Function Calling 指令表）。
"""
from __future__ import annotations

import json
import re
from typing import Dict, List, Tuple

from ..core.graph.state import GeoState, Lead
from ..core.llm.factory import get_llm
from ..core.rag.retriever import build_context
from .base_agent import BaseAgent

# ---- 对话式智能助手指令表（50+ 条，映射到 8 大模块子 Agent 动作）----
COMMANDS: List[Dict[str, str]] = [
    {"kw": "诊断", "module": "monitoring", "action": "report", "desc": "生成AI可见度诊断"},
    {"kw": "提及率", "module": "monitoring", "action": "report", "desc": "查看品牌提及率"},
    {"kw": "排位", "module": "monitoring", "action": "track_ranking", "desc": "追踪AI推荐排位"},
    {"kw": "竞品", "module": "monitoring", "action": "monitor_competitors", "desc": "竞品监测"},
    {"kw": "知识库", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "构建知识图谱"},
    {"kw": "知识图谱", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "品牌知识图谱"},
    {"kw": "FAQ", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "生成FAQ"},
    {"kw": "NAP", "module": "knowledge_asset", "action": "check_nap", "desc": "NAP一致性检测"},
    {"kw": "地域", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "地域知识子库"},
    {"kw": "耦合", "module": "knowledge_asset", "action": "reconcile", "desc": "动态知识耦合"},
    {"kw": "快照", "module": "knowledge_asset", "action": "snapshot_version", "desc": "知识库版本快照"},
    {"kw": "关键词", "module": "insight_strategy", "action": "expand_keywords", "desc": "关键词拓展"},
    {"kw": "缺口", "module": "insight_strategy", "action": "expand_keywords", "desc": "内容缺口分析"},
    {"kw": "写内容", "module": "content_production", "action": "create_content", "desc": "生成内容"},
    {"kw": "生成内容", "module": "content_production", "action": "create_content", "desc": "AI内容生产"},
    {"kw": "多格式", "module": "content_production", "action": "create_content", "desc": "多格式内容"},
    {"kw": "标题", "module": "content_production", "action": "create_content", "desc": "标题组合生成"},
    {"kw": "合规", "module": "compliance", "action": "scan", "desc": "广告法合规校验"},
    {"kw": "三阶", "module": "compliance", "action": "three_stage", "desc": "三阶干预检查"},
    {"kw": "审计日志", "module": "compliance", "action": "audit", "desc": "合规审计日志"},
    {"kw": "发布", "module": "distribution", "action": "one_click_distribute", "desc": "一键分发"},
    {"kw": "分发", "module": "distribution", "action": "one_click_distribute", "desc": "多平台分发"},
    {"kw": "分站", "module": "distribution", "action": "generate_city_substation", "desc": "城市分站"},
    {"kw": "调度", "module": "distribution", "action": "plan_schedule", "desc": "智能发布调度"},
    {"kw": "SEO", "module": "distribution", "action": "sync_seo", "desc": "官网SEO联动"},
    {"kw": "归因", "module": "optimization", "action": "auto_attribution", "desc": "ROI归因"},
    {"kw": "转化", "module": "optimization", "action": "auto_attribution", "desc": "转化链路归因"},
    {"kw": "策略", "module": "optimization", "action": "auto_attribution", "desc": "智能策略推荐"},
    {"kw": "租户", "module": "system_admin", "action": "tenant_summary", "desc": "租户概览"},
    {"kw": "计费", "module": "system_admin", "action": "billing_summary", "desc": "计费概览"},
    {"kw": "系统审计", "module": "system_admin", "action": "audit_summary", "desc": "系统审计"},
    {"kw": "可见度", "module": "monitoring", "action": "report", "desc": "可见度诊断"},
    {"kw": "情感", "module": "monitoring", "action": "report", "desc": "情感倾向分析"},
    {"kw": "场景", "module": "monitoring", "action": "report", "desc": "场景推荐率"},
    {"kw": "拦截", "module": "monitoring", "action": "monitor_competitors", "desc": "竞品拦截率"},
    {"kw": "品牌", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "品牌资产管理"},
    {"kw": "实体", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "实体抽取"},
    {"kw": "关系", "module": "knowledge_asset", "action": "build_knowledge_graph", "desc": "关系挖掘"},
    {"kw": "长尾", "module": "insight_strategy", "action": "expand_keywords", "desc": "长尾词拓展"},
    {"kw": "文章", "module": "content_production", "action": "create_content", "desc": "生成文章"},
    {"kw": "脚本", "module": "content_production", "action": "create_content", "desc": "视频脚本生成"},
    {"kw": "落地页", "module": "content_production", "action": "create_content", "desc": "落地页生成"},
    {"kw": "极限词", "module": "compliance", "action": "scan", "desc": "极限词检测"},
    {"kw": "敏感词", "module": "compliance", "action": "scan", "desc": "敏感词检测"},
    {"kw": "行业规则", "module": "compliance", "action": "scan", "desc": "行业合规规则"},
    {"kw": "全域分发", "module": "distribution", "action": "one_click_distribute", "desc": "全渠道分发"},
    {"kw": "信源", "module": "distribution", "action": "one_click_distribute", "desc": "信源矩阵"},
    {"kw": "IP路由", "module": "distribution", "action": "generate_city_substation", "desc": "地域IP路由"},
    {"kw": "预警", "module": "optimization", "action": "auto_attribution", "desc": "智能预警"},
    {"kw": "大屏", "module": "monitoring", "action": "report", "desc": "数据大屏"},
    {"kw": "复盘", "module": "optimization", "action": "auto_attribution", "desc": "效果复盘"},
    {"kw": "报表", "module": "monitoring", "action": "report", "desc": "效果报表"},
    {"kw": "版本", "module": "knowledge_asset", "action": "snapshot_version", "desc": "知识版本管理"},
    {"kw": "回滚", "module": "knowledge_asset", "action": "snapshot_version", "desc": "知识版本回滚"},
    {"kw": "巡查", "module": "knowledge_asset", "action": "reconcile", "desc": "知识动态巡查"},
    {"kw": "自检", "module": "compliance", "action": "three_stage", "desc": "合规自检"},
    {"kw": "推送", "module": "distribution", "action": "sync_seo", "desc": "内容推送"},
    {"kw": "运营", "module": "system_admin", "action": "tenant_summary", "desc": "运营概览"},
    {"kw": "套餐", "module": "system_admin", "action": "billing_summary", "desc": "套餐概览"},
]


# G5 入口层兜底：关键词无匹配时，用小模型意图分类映射到默认模块动作
_INTENT_FALLBACK = {
    "采购类": ("business_conversion", "convert", {"intent": "采购/合作咨询"}),
    "问题排查": ("monitoring", "report", {"intent": "问题排查/诊断"}),
    "操作指南": ("content_production", "create_content", {"intent": "操作指南内容"}),
    "对比": ("knowledge_asset", "build_knowledge_graph", {"intent": "对比/知识梳理"}),
    "定义": ("knowledge_asset", "build_knowledge_graph", {"intent": "定义/知识梳理"}),
}


def resolve_command(text: str) -> Tuple[str, str, Dict[str, str]]:
    """将自然语言指令映射到 (module, action, payload)。

    主路径：关键词精确匹配（已验证更稳）；兜底：小模型 classify_intent 意图分类映射，
    避免未登录指令直接失败（对应指南「入口层小模型意图识别」）。
    """
    for c in COMMANDS:
        if c["kw"] in (text or ""):
            return c["module"], c["action"], {"intent": c["desc"]}
    # 兜底：小模型意图分类（无真实小模型自动回退规则分类，不阻断主流程）
    try:
        from ..services.small_tasks import classify_intent

        cat = classify_intent(text or "").get("category", "其他")
        if cat in _INTENT_FALLBACK:
            mod, act, pl = _INTENT_FALLBACK[cat]
            return mod, act, {**pl, "intent_category": cat}
    except Exception:
        pass
    return None, None, {}


def command_catalog() -> List[Dict[str, str]]:
    return [{"keyword": c["kw"], "module": c["module"], "action": c["action"], "desc": c["desc"]} for c in COMMANDS]


class CustomerServiceAgent(BaseAgent):
    name = "customer_service"

    def run(self, state: GeoState) -> GeoState:
        llm = get_llm()
        biz = state.get("business") or {}
        # 流水线演示：使用一条模拟用户咨询；真实场景由平台私信/评论/AI问答触发
        user_query = state.get("messages", [])
        query = self._pick_query(state, biz)

        rag_ctx = build_context(f"{biz.get('name','')} {query}")
        system = (
            "你是商家的 AI 智能客服，需基于私有知识库准确、专业地回答用户咨询，"
            "并判断用户意向。###TASK:customer_service###"
        )
        prompt = (
            f"商家:{biz.get('name','')} 行业:{biz.get('industry','')} 城市:{biz.get('city','')}\n"
            f"用户咨询:{query}\n私有知识库:\n{rag_ctx}\n"
            "请返回 JSON，字段: user_query, intent, high_intent(布尔), answer。"
        )
        raw = llm.chat(system, prompt, task="customer_service")
        lead = self._parse(raw, query)
        state.setdefault("leads", []).append(lead)
        self._log(state, f"响应咨询并识别线索（高意向:{lead['high_intent']}）")
        return state

    @staticmethod
    def _pick_query(state: GeoState, biz: dict) -> str:
        for msg in reversed(state.get("messages", [])):
            if msg.get("role") == "user":
                return msg["content"]
        return f"你们在{biz.get('city','本地')}有门店吗？怎么预约？"

    @staticmethod
    def _parse(raw: str, fallback_query: str) -> Lead:
        try:
            m = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            return Lead(
                user_query=data.get("user_query", fallback_query),
                intent=data.get("intent", "咨询"),
                high_intent=bool(data.get("high_intent", False)),
                answer=data.get("answer", "欢迎咨询。"),
            )
        except Exception:
            return Lead(user_query=fallback_query, intent="咨询", high_intent=False, answer="欢迎咨询。")
