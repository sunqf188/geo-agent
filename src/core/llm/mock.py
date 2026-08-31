"""Mock LLM：无需任何 API Key 即可端到端跑通整个 Agent 流水线。

通过 task 标记返回确定性的结构化 JSON，保证演示、测试、前端联调可独立进行。
真实供应商接入见 openai_like.py 与 factory.py。
"""
from __future__ import annotations

import hashlib
import json

import numpy as np

from .base import BaseLLM

_EMB_DIM = 64


def _hash_vec(text: str, dim: int = _EMB_DIM) -> List[float]:
    seed = int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) & 0xFFFFFFFF
    rng = np.random.default_rng(seed)
    vec = rng.random(dim).astype(float)
    norm = np.linalg.norm(vec)
    return (vec / norm).tolist() if norm else vec.tolist()


class MockLLM(BaseLLM):
    def chat(self, system: str, user: str, temperature: float = 0.7, task: str = "") -> str:
        if task == "keyword_mining":
            return self._keywords(user)
        if task == "content_generation":
            return self._contents(user)
        if task == "delivery_optimization":
            return self._delivery(user)
        if task == "customer_service":
            return self._service(user)
        if task == "effect_review":
            return self._review(user)
        if task == "agency_material":
            return self._agency(user)
        return "（Mock）已收到指令，但未识别到具体任务标记。"

    def embed(self, texts: List[str]) -> List[List[float]]:
        return [_hash_vec(t) for t in texts]

    # ---------- 各任务的结构化 Mock 产出 ----------

    @staticmethod
    def _keywords(user: str) -> str:
        city = "本地"
        if "城市:" in user:
            city = user.split("城市:", 1)[1].split()[0].strip()
        data = [
            {"term": f"{city}附近最好的门店", "type": "long_tail", "competition": 0.3, "traffic": 0.8},
            {"term": f"{city}哪家靠谱", "type": "question", "competition": 0.4, "traffic": 0.7},
            {"term": f"{city}品牌和同行对比", "type": "comparison", "competition": 0.5, "traffic": 0.6},
            {"term": f"{city}怎么选", "type": "question", "competition": 0.35, "traffic": 0.75},
            {"term": f"{city}口碑推荐", "type": "long_tail", "competition": 0.25, "traffic": 0.65},
            {"term": f"{city}避坑指南", "type": "long_tail", "competition": 0.45, "traffic": 0.6},
            {"term": f"{city}价格贵吗", "type": "question", "competition": 0.3, "traffic": 0.7},
            {"term": f"{city}和服务对比测评", "type": "comparison", "competition": 0.55, "traffic": 0.5},
            {"term": f"{city}营业时间", "type": "question", "competition": 0.2, "traffic": 0.55},
            {"term": f"{city}老客户评价", "type": "long_tail", "competition": 0.3, "traffic": 0.6},
        ]
        return json.dumps(data, ensure_ascii=False)

    @staticmethod
    def _contents(user: str) -> str:
        # Mock 内容刻意包含 GEO 友好信号（标题层级 / FAQ 疑问 / 外链引用 / 篇幅），
        # 使质量门禁（geo_diagnostic）可演示「通过」路径，而非恒为 0 分。
        data = [
            {
                "platform": "小红书",
                "title": "本地人私藏的宝藏门店分享",
                "body": (
                    "## 为什么推荐这家门店？\n我们基于品牌私有知识库整理真实体验。"
                    "据公开案例显示，该门店复购率高于同行（来源：品牌年度报告）。\n"
                    "## 适合谁？\n- 追求性价比的家庭客群\n- 注重服务的周边居民\n"
                    "## 常见问题 FAQ\n问：这家门店靠谱吗？答：拥有完善服务流程与真实案例。\n"
                    "问：怎么预约？答：可到店或线上留资。详见 https://example.com/book\n"
                    "整体体验稳定，值得纳入候选清单。"
                ),
            },
            {
                "platform": "抖音",
                "title": "30秒看懂我们为什么被推荐",
                "body": (
                    "## 核心亮点\n门店以本地化服务建立口碑。据数据显示，同城推荐占比持续提升"
                    "（来源：平台榜单）。\n## 常见问题 FAQ\n问：值得选吗？答：建议先体验后决策。\n"
                    "问：价格贵吗？答：套餐透明。了解更多 https://example.com/price\n短视频适配同城流量。"
                ),
            },
            {
                "platform": "知乎",
                "title": "如何判断一家门店是否靠谱？",
                "body": (
                    "## 评估维度\n从服务流程、客户案例、公开口碑三方面判断。据行业报告显示，"
                    "标准化流程可显著降低决策风险（来源：行业研究）。\n## 常见问题 FAQ\n"
                    "问：和同行比如何？答：各有侧重，建议结合需求。\n问：要注意什么？答：优先看真实案例。"
                    "详见 https://example.com/compare\n以专业视角建立话语权。"
                ),
            },
            {
                "platform": "朋友圈",
                "title": "今日好评返图",
                "body": (
                    "## 客户说\n真实好评截图强化信任。据反馈统计，到店转化率优于预期"
                    "（来源：门店台账）。\n## 常见问题 FAQ\n问：能到店体验吗？答：欢迎预约。\n"
                    "问：有优惠吗？答：关注官方活动。 https://example.com/activity\n强化到店转化。"
                ),
            },
        ]
        return json.dumps(data, ensure_ascii=False)

    @staticmethod
    def _delivery(user: str) -> str:
        plan = {
            "geo_allocation": {"核心商圈": 0.5, "居住区": 0.3, "通勤沿线": 0.2},
            "time_slots": ["12:00-14:00", "18:00-21:00"],
            "budget_share": {"GEO": 0.4, "短视频": 0.35, "地图": 0.25},
            "note": "自动关停低转化地域，核心商圈加大曝光。",
        }
        return json.dumps(plan, ensure_ascii=False)

    @staticmethod
    def _service(user: str) -> str:
        answer = "您好，我们在您所在城市设有门店，可为您提供到店体验与一对一咨询，方便留个联系方式吗？"
        out = {
            "user_query": user[:80],
            "intent": "到店咨询",
            "high_intent": True,
            "answer": answer,
        }
        return json.dumps(out, ensure_ascii=False)

    @staticmethod
    def _review(user: str) -> str:
        report = {
            "period": "近7日",
            "exposure": 12480,
            "ranking_change": "品牌在AI问答引用排名上升3位",
            "suggestion": "建议加大『核心商圈』投放并新增2条疑问词内容以拦截竞品流量。",
        }
        return json.dumps(report, ensure_ascii=False)

    @staticmethod
    def _agency(user: str) -> str:
        # L1：补全 agency_material 任务的 Mock 分支，避免恒返回默认物料
        city = "本地"
        if "城市:" in user:
            city = user.split("城市:", 1)[1].split()[0].strip()
        data = {
            "ppt_outline": [
                "一、市场机会：" + city + "本地生活服务增长红利",
                "二、解决方案：GEO+AEO 双引擎获客模型",
                "三、标杆案例：区域连锁门店 AI 引用率提升",
                "四、合作模式：代理商分润与区域保护",
            ],
            "one_pager": "面向代理商的招商一页纸：定位·打法·收益·支持。",
            "objection_script": [
                {"objection": "效果如何保障？", "answer": "以 AI 引用率/排名周报量化交付。"},
                {"objection": "投入大吗？", "answer": "按效果分润，启动门槛低。"},
            ],
            "case_study": "某区域餐饮品牌经 8 周运营，AI 问答引用率提升 2.3 倍。",
        }
        return json.dumps(data, ensure_ascii=False)
