"""品牌知识资产模块：导入品牌素材、构建知识图谱（P0 实体抽取/一致性校验），调度 GEO/AEO 优化。"""
from __future__ import annotations

from .base import ModuleAgent


class KnowledgeAssetModule(ModuleAgent):
    module_key = "knowledge_asset"
    display_name = "品牌知识资产"
    description = "沉淀品牌/产品/地域知识，构建可检索知识图谱，支撑全链路生成与优化。"
    action_map = {
        "import_brand_assets": ["geo_optimization"],
        "build_knowledge_graph": [],  # 由 _build_kg 自定义处理
        "check_nap": [],  # 由 _check_nap 自定义处理（P3/C）
        "reconcile": [],  # 由 _reconcile 自定义处理（P5/G3）
        "snapshot_version": [],  # 由 _snapshot 自定义处理（P5/G4）
        "manage_faq": [],  # 由 _manage_faq 自定义处理（P6/N3）
    }
    default_agents = ["geo_optimization", "aeo_optimization"]

    def run_instruction(self, instruction: dict) -> dict:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        if action == "build_knowledge_graph":
            return self._build_kg()
        if action == "check_nap":
            return self._check_nap(instruction)
        if action == "reconcile":
            return self._reconcile(instruction)
        if action == "snapshot_version":
            return self._snapshot(instruction)
        if action == "manage_faq":
            return self._manage_faq(instruction)
        return super().run_instruction(instruction)

    def _check_nap(self, instruction: dict) -> dict:
        from ...tools.nap_check import check_nap

        payload = instruction.get("payload") or {}
        registry = payload.get("registry") or {}
        biz = (payload.get("reference") or {})
        issues = check_nap(registry, biz)
        return {
            "module": self.module_key,
            "action": "check_nap",
            "result": {"issues": issues, "count": len(issues)},
        }

    def _build_kg(self) -> dict:
        from ...core.kg import ConsistencyCheck, EntityExtractor, KnowledgeGraph
        from ...core.kg.industry import enrich_entities
        from ...memory.store import get_business

        biz = get_business() or {}
        text = " ".join([
            str(biz.get("name", "")), str(biz.get("industry", "")),
            str(biz.get("city", "")), str(biz.get("geo_scope", "")),
            str(biz.get("description", "")),
        ])
        # P9-E 大小模型协同：知识入库前用「清洗」小模型任务去噪（模块级独立小模型，失败回退规则）
        from ...services.small_tasks import clean_text

        clean_info = clean_text(text, module_key=self.module_key)
        text = clean_info["cleaned"]
        extractor = EntityExtractor()
        ents = extractor.extract_from_business(biz) if biz.get("name") else extractor.extract(text)
        # P3/E 行业语义库：为实体打行业标签
        ents = enrich_entities(ents, biz.get("industry", ""))
        kg = KnowledgeGraph()
        kg.add_document("brand", text)
        cc = ConsistencyCheck()
        incons = cc.check([{"doc_id": "brand", "entities": ents}])
        faq = self._build_faq(biz, ents)
        # P4-4 载体+行业双知识库体系：区分品牌载体库 与 行业语义库
        industry_terms = [e for e in ents if e.get("industry_term")]
        brand_entities = [e for e in ents if not e.get("industry_term")]
        return {
            "module": self.module_key,
            "action": "build_knowledge_graph",
            "result": {
                "entities": ents,
                "relations": kg.relations(),
                "inconsistencies": incons,
                "faq_pairs": faq,
                "entity_count": len(ents),
                "brand_kb": brand_entities,        # 品牌载体知识库
                "industry_kb": industry_terms,     # 行业语义知识库
                "clean_info": clean_info,          # P9-E 小模型清洗结果
            },
        }

    def _build_faq(self, biz: dict, ents: list) -> list:
        """生成 FAQ 结构库（真实优先，失败回退模板）。"""
        from ...core.llm.factory import get_llm_for_module

        name = biz.get("name", "") or "本品牌"
        industry = biz.get("industry", "") or "服务"
        city = biz.get("city", "") or "本地"
        try:
            llm = get_llm_for_module("knowledge_asset")
            raw = llm.chat(
                "你是品牌知识库 FAQ 生成专家。###TASK:kg_faq###",
                f"品牌:{name} 行业:{industry} 城市:{city}\n"
                "基于品牌知识生成 5 条用户最关心的 FAQ 问答对，仅返回 JSON 数组：{\"q\":..., \"a\":...}。",
                task="kg_faq",
            )
            import json
            import re

            m = re.search(r"\[.*\]", raw, re.S)
            data = json.loads(m.group(0)) if m else json.loads(raw)
            out = []
            for d in data:
                q = d.get("q") or d.get("问")
                a = d.get("a") or d.get("答")
                if q and a:
                    out.append({"q": q, "a": a})
            if out:
                return out
        except Exception:
            pass
        # 模板回退
        return [
            {"q": f"{name} 是做什么的？", "a": f"{name} 是一家位于{city}的{industry}品牌。"},
            {"q": f"{city}{industry}选 {name} 靠谱吗？", "a": f"{name} 提供标准化{industry}服务，支持到店体验。"},
            {"q": f"{name} 有哪些核心优势？", "a": f"本地化服务、真实案例与透明报价。"},
            {"q": f"如何联系 {name}？", "a": f"可到店或通过官网留资预约。"},
            {"q": f"{name} 的服务范围覆盖哪些区域？", "a": f"主要覆盖{city}及其周边区域。"},
        ]

    def _reconcile(self, instruction: dict | None = None) -> dict:
        from ...core.kg.coupling import reconcile
        from ...memory.store import get_business

        biz = get_business() or {}
        return {
            "module": self.module_key,
            "action": "reconcile",
            "result": reconcile(biz),
        }

    def _snapshot(self, instruction: dict) -> dict:
        from ...services.knowledge_version import snapshot, list_versions
        from ...memory.store import get_business

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        payload = instruction.get("payload") or {}
        kg = self._build_kg().get("result", {})
        res = snapshot(mid, kg, note=payload.get("note", ""))
        return {
            "module": self.module_key,
            "action": "snapshot_version",
            "result": {"snapshot": res, "versions": list_versions(mid)},
        }

    def _manage_faq(self, instruction: dict) -> dict:
        from ...services.faq_lib import import_faq, list_faq
        from ...memory.store import get_business

        biz = get_business() or {}
        mid = int(biz.get("merchant_id", 0) or 0)
        payload = instruction.get("payload") or {}
        imported = 0
        if payload.get("items"):
            imported = import_faq(mid, payload["items"], category=payload.get("category", ""))
        return {
            "module": self.module_key,
            "action": "manage_faq",
            "result": {"imported": imported, "faq": list_faq(mid, payload.get("category", ""))},
        }
