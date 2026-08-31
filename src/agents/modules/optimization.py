"""优化迭代模块：自动归因、内容质量校验、基于效果闭环迭代。"""
from __future__ import annotations

from .base import ModuleAgent


class OptimizationModule(ModuleAgent):
    module_key = "optimization"
    display_name = "优化迭代"
    description = "对生成内容与投放效果自动归因，执行质量校验并驱动下一轮优化迭代。"
    action_map = {
        "auto_attribution": ["attribution"],
        "quality_check": [],  # 由 _quality_check 自定义处理
        "generate_llms_txt": [],  # 由 _generate_llms_txt 自定义处理（P7-B/4.2.1）
        "recommend_plan": [],  # 由 _recommend_plan 自定义处理（P7-B/4.2.3）
        # G6：大模型结构化数据生成（JSON-LD Schema Markup）
        "generate_schema": [],
    }
    default_agents = ["effect_review", "attribution"]

    def run_instruction(self, instruction: dict) -> dict:
        action = (instruction.get("action") or "default") if isinstance(instruction, dict) else "default"
        if action == "quality_check":
            return self._quality_check(instruction)
        if action == "generate_llms_txt":
            return self._generate_llms_txt(instruction)
        if action == "recommend_plan":
            return self._recommend_plan(instruction)
        if action == "generate_schema":
            return self._generate_schema(instruction)
        return super().run_instruction(instruction)

    def _quality_check(self, instruction: dict) -> dict:
        from ...memory.store import get_business, get_last_state
        from ...tools.quality_tool import check_quality

        payload = instruction.get("payload") or {}
        text = payload.get("text") or ""
        kw = payload.get("keyword", "")
        if not text:
            last = get_last_state() or {}
            contents = last.get("contents") or []
            if contents:
                text = " ".join([c.get("body", "") for c in contents])
        if not text:
            biz = get_business() or {}
            text = str(biz.get("description", ""))
            kw = payload.get("keyword", "")
        return {
            "module": self.module_key,
            "action": "quality_check",
            "result": check_quality(text, keyword=kw),
        }

    def _generate_llms_txt(self, instruction: dict) -> dict:
        from ...memory.store import get_business
        from ...tools.llms_txt import build_llms_txt

        biz = get_business() or {}
        payload = instruction.get("payload") or {}
        r = build_llms_txt(biz, site_url=payload.get("site_url", ""))
        return {"module": self.module_key, "action": "generate_llms_txt", "result": r}

    def _recommend_plan(self, instruction: dict) -> dict:
        """基于 AI 收录监测与诊断，输出问题列表 + 可执行优化方案 + 内容生成预填参数。"""
        from ...memory.store import get_business
        from ...tools.geo_diagnostic import diagnose_brand

        biz = get_business() or {}
        diag = diagnose_brand(biz)

        issues: list = []
        plans: list = []
        # 可见性不足 → 增加问答/软文投放
        if diag.get("visibility", 100) < 70:
            issues.append({"level": "high", "desc": f"AI 可见性偏低（{diag.get('visibility')}）"})
            plans.append({
                "issue": "可见性不足",
                "steps": ["增加问答内容投放", "优化并部署 llms.txt", "向 AI 数据源提交品牌信息"],
                "prefill": {"module": "content_production", "action": "generate",
                            "payload": {"format": "问答", "keyword": biz.get("industry", "")}},
            })
        # 结构化不足 → 生成 llms.txt
        if diag.get("structure", 100) < 70:
            issues.append({"level": "high", "desc": f"结构化数据不足（{diag.get('structure')}）"})
            plans.append({
                "issue": "信息不准确/结构化弱",
                "steps": ["部署 llms.txt 联系方式与业务", "补充 JSON-LD 结构化数据"],
                "prefill": {"module": "optimization", "action": "generate_llms_txt", "payload": {}},
            })
        # 权威性不足 → 引用/合规
        if diag.get("authority", 100) < 70:
            issues.append({"level": "mid", "desc": f"权威性不足（{diag.get('authority')}）"})
            plans.append({
                "issue": "权威性不足",
                "steps": ["增加权威引用与数据来源", "生成差异化 FAQ 强化信任"],
                "prefill": {"module": "knowledge_asset", "action": "manage_faq", "payload": {}},
            })
        if not issues:
            issues.append({"level": "ok", "desc": "当前 GEO 健康度良好，维持内容更新节奏"})
        return {
            "module": self.module_key,
            "action": "recommend_plan",
            "result": {"issues": issues, "plans": plans, "diagnose": diag},
        }

    def _generate_schema(self, instruction: dict) -> dict:
        """G6 大模型任务③：生成 JSON-LD 结构化数据（FAQ/Article/Breadcrumb 等）。"""
        from ...services.schema_gen import generate_schema

        payload = (instruction.get("payload") or {}) if isinstance(instruction, dict) else {}
        schema_type = payload.get("schema_type", "FAQ")
        res = generate_schema(payload, schema_type=schema_type, module_key=self.module_key)
        return {"module": self.module_key, "action": "generate_schema", "result": res, "source": res.get("source")}
