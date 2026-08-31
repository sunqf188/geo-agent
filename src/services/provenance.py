"""语义指纹溯源（P1-A / 白皮书 1.2）：识别 AI 平台答案对品牌资产的「隐性引用」。

- 对品牌资产文本与 AI 答案做高维向量余弦相似度（复用 G3 embedding 角色小模型）；
- 引入**自适应阈值**：按平台累积样本，阈值 = mean - k·std，应对不同 AI 平台语义表达差异；
- 较旧方案的「精确子串匹配」可识别改写/意译类隐性引用，弥补监测盲区。
真实缺失时 embedding 自动回落 Mock，仍可跑通算法逻辑（向量确定性）。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

import numpy as np

DEFAULT_THRESHOLD = 0.6
# 每平台累积的相似度样本（进程内；样本充足后切换为自适应阈值）
_platform_scores: Dict[str, List[float]] = {}


def cosine(a: List[float], b: List[float]) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def collect_brand_assets(merchant_id: int = 0) -> List[str]:
    """收集品牌资产文本（品牌名/简介 + FAQ 问答），作为语义指纹比对基准。"""
    from ..memory.store import get_business
    from ..services.faq_lib import list_faq

    biz = get_business() or {}
    assets: List[str] = []
    name = biz.get("name")
    if name:
        assets.append(str(name))
    desc = biz.get("description")
    if desc:
        assets.append(str(desc))
    try:
        for f in list_faq(merchant_id, ""):
            q = f.get("question")
            a = f.get("answer")
            if q:
                assets.append(str(q))
            if a:
                assets.append(str(a))
    except Exception:
        pass
    seen: set[str] = set()
    out: List[str] = []
    for t in assets:
        t = (t or "").strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def adaptive_threshold(platform: str) -> float:
    scores = _platform_scores.get(platform)
    if not scores or len(scores) < 3:
        return DEFAULT_THRESHOLD
    import statistics

    m = statistics.mean(scores)
    sd = statistics.pstdev(scores)
    return float(max(0.3, min(0.9, m - 1.0 * sd)))


def detect_citation(
    brand_assets: List[str],
    ai_answer: str,
    platform: str = "",
    threshold: Optional[float] = None,
    embed_fn: Optional[Callable[[List[str]], List[List[float]]]] = None,
) -> Dict[str, Any]:
    """检测 AI 答案是否隐性引用了品牌资产。

    返回 {implicit, score, matched_asset, threshold, method, asset_index}。
    embed_fn 可注入（测试用），默认走 embedding 角色小模型。
    """
    if not brand_assets or not ai_answer:
        return {
            "implicit": False, "score": 0.0, "matched_asset": None,
            "threshold": threshold or DEFAULT_THRESHOLD, "method": "semantic", "asset_index": -1,
        }
    if embed_fn is None:
        from ..core.llm.factory import get_embed_llm

        embed_fn = get_embed_llm("monitoring").embed
    asset_vecs = embed_fn(brand_assets)
    ans_vec = embed_fn([ai_answer])[0]
    sims = [cosine(ans_vec, v) for v in asset_vecs]
    best_i = int(max(range(len(sims)), key=lambda i: sims[i])) if sims else -1
    score = max(sims) if sims else 0.0
    thr = threshold if threshold is not None else adaptive_threshold(platform)
    if platform:
        _platform_scores.setdefault(platform, []).append(score)
    return {
        "implicit": bool(score >= thr),
        "score": round(score, 4),
        "matched_asset": brand_assets[best_i] if best_i >= 0 else None,
        "threshold": round(thr, 4),
        "method": "semantic",
        "asset_index": best_i,
    }


def record_match(question: str, platform: str, brand: str, result: Dict[str, Any]) -> None:
    """落库 CitationMatch，供追溯与自适应阈值累积。失败静默。"""
    try:
        from ..core.db.engine import SessionLocal
        from ..core.db.models import CitationMatch

        with SessionLocal() as s:
            s.add(CitationMatch(
                question=question[:500], platform=platform, brand=brand[:120],
                matched_asset=(result.get("matched_asset") or "")[:500],
                score=result.get("score", 0.0),
                implicit=bool(result.get("implicit")),
                threshold=result.get("threshold", DEFAULT_THRESHOLD),
            ))
            s.commit()
    except Exception:
        pass
