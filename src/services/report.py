"""诊断报告导出服务（P5/G1）：聚合健康度/知识/缺口，渲染 HTML，可导出 PDF。

依赖 weasyprint 时导出 PDF；无依赖时返回 HTML（保证主流程不中断）。
"""
from __future__ import annotations

from typing import Any, Dict


def _section(title: str, body: str) -> str:
    return f"<h2>{title}</h2>{body}"


def build_html(merchant_id: int = 1) -> str:
    from ..services import dashboard as dashboard_svc
    from ..agents.modules.knowledge_asset import KnowledgeAssetModule
    from ..agents.modules.monitoring import MonitoringModule

    health = dashboard_svc.health_score(merchant_id)
    kg = KnowledgeAssetModule().run_instruction({"action": "build_knowledge_graph"}).get("result", {})
    try:
        ranking = MonitoringModule().run_instruction({"action": "track_ranking"}).get("result", {})
    except Exception:
        ranking = {}

    dims = health.get("dimensions", {})
    dim_rows = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in dims.items()) or "<tr><td colspan='2'>无</td></tr>"
    entities = kg.get("entity_count", 0)
    html = f"""<html><head><meta charset="utf-8"><title>GEO 诊断报告</title></head><body>
<h1>智枢GEO AI可见度诊断报告</h1>
{_section("综合健康度", f"<p>总分 <b>{health.get('score', 0)}</b></p><table border='1'>{dim_rows}</table>")}
{_section("知识资产", f"<p>实体数：{entities}</p>")}
{_section("排位监测", f"<pre>{ranking}</pre>")}
<p style="color:#888">本报告由智枢GEO自动生成（P5/G1）</p>
</body></html>"""
    return html


def export(merchant_id: int = 1, fmt: str = "html") -> Dict[str, Any]:
    html = build_html(merchant_id)
    if fmt == "pdf":
        try:
            from weasyprint import HTML

            return {"format": "pdf", "content": HTML(string=html).write_pdf(), "html": html}
        except Exception:
            return {"format": "html", "content": html, "note": "weasyprint 不可用，回退 HTML"}
    return {"format": "html", "content": html}
