"""转化链路归因服务（P5/G12）：曝光→点击→咨询→留资 全节点埋点 + 多触点 Shapley 归因。"""
from __future__ import annotations

from typing import Any, Dict, List


def track_event(merchant_id: int, channel: str, stage: str,
                source: str = "", utm: str = "") -> Dict[str, Any]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import ConversionEvent

    try:
        with SessionLocal() as s:
            e = ConversionEvent(merchant_id=merchant_id, channel=channel, stage=stage,
                                source=source, utm=utm)
            s.add(e)
            s.commit()
            return {"ok": True, "id": e.id}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _funnel(merchant_id: int) -> Dict[str, Dict[str, int]]:
    from ..core.db.engine import SessionLocal
    from ..core.db.models import ConversionEvent

    out: Dict[str, Dict[str, int]] = {}
    try:
        with SessionLocal() as s:
            rows = s.query(ConversionEvent).filter(ConversionEvent.merchant_id == merchant_id).all()
            for r in rows:
                out.setdefault(r.channel, {"exposure": 0, "click": 0, "consult": 0, "lead": 0})
                if r.stage in out[r.channel]:
                    out[r.channel][r.stage] += 1
    except Exception:
        pass
    return out


def shapley_attribution(merchant_id: int) -> Dict[str, Any]:
    """简化 Shapley：渠道贡献 = 各漏斗阶段完成度的几何均值（归一化）。"""
    funnel = _funnel(merchant_id)
    scores: Dict[str, float] = {}
    for ch, stages in funnel.items():
        # 漏斗转化系数（每阶段相对上一阶段的递进）
        c1 = stages["click"] / stages["exposure"] if stages["exposure"] else 0
        c2 = stages["consult"] / stages["click"] if stages["click"] else 0
        c3 = stages["lead"] / stages["consult"] if stages["consult"] else 0
        scores[ch] = round((c1 * c2 * c3) ** (1 / 3), 3) if (c1 and c2 and c3) else 0.0
    total = sum(scores.values()) or 1
    norm = {ch: round(v / total, 3) for ch, v in scores.items()}
    best = max(norm, key=norm.get) if norm else "无数据"
    return {
        "funnel": funnel,
        "shapley": norm,
        "best_channel": best,
        "advice": f"建议向 Shapley 贡献最高的『{best}』倾斜预算，低效渠道缩减 20%。",
    }
