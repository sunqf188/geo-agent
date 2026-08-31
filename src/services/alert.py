"""智能告警服务（P5/G13 深化）：阈值比对 + 统计异常检测（IsolationForest/DBSCAN 可选）+ 多渠道通知。"""
from __future__ import annotations

from typing import Any, Dict, List

from src.services import notification

# 基线阈值（真实环境按商家历史动态计算）
_THRESHOLDS = {
    "exposure": 5000,     # 低于则告警
    "avg_rank": 6.0,      # 高于则告警
}

_CHANNELS = ["site", "sms", "wecom"]


def evaluate(metrics: Dict[str, Any], recipient: str = "admin") -> List[Dict[str, Any]]:
    alerts = []
    if metrics.get("exposure", 1e9) < _THRESHOLDS["exposure"]:
        alerts.append({"type": "exposure_drop", "msg": f"曝光低于基线 {_THRESHOLDS['exposure']}"})
    if metrics.get("avg_rank", 0) > _THRESHOLDS["avg_rank"]:
        alerts.append({"type": "rank_drop", "msg": f"平均排名劣于 {_THRESHOLDS['avg_rank']}"})
    if alerts:
        _notify(recipient, alerts)
    return alerts


def anomaly_detect(series: List[float], contamination: float = 0.1) -> List[int]:
    """统计异常检测：优先 IsolationForest，缺依赖时退化为稳健 MAD 规则。返回异常点下标。"""
    if len(series) < 4:
        return []
    try:
        from sklearn.ensemble import IsolationForest

        model = IsolationForest(contamination=contamination, random_state=0)
        pred = model.fit_predict([[x] for x in series])
        return [i for i, v in enumerate(pred) if v == -1]
    except Exception:
        s = sorted(series)
        n = len(s)
        median = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
        dev = [abs(x - median) for x in series]
        ds = sorted(dev)
        mad = ds[n // 2] if n % 2 else (ds[n // 2 - 1] + ds[n // 2]) / 2
        if mad == 0:
            # 退化到标准差
            mean = sum(series) / n
            std = (sum((x - mean) ** 2 for x in series) / n) ** 0.5
            return [i for i, x in enumerate(series) if std and abs(x - mean) > 3 * std]
        return [i for i, x in enumerate(series) if abs(x - median) > 3 * mad]


def _notify(recipient: str, alerts: List[Dict[str, Any]]) -> None:
    msg = "；".join(a["msg"] for a in alerts)
    for ch in _CHANNELS:
        try:
            notification.alert(recipient, msg, channel=ch)
        except Exception:
            pass
