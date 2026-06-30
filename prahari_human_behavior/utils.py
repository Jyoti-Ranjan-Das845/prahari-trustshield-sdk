from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import precision_recall_curve, roc_auc_score, roc_curve


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def json_dumps(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def json_loads(value: Any) -> Any:
    if isinstance(value, str):
        return json.loads(value)
    if isinstance(value, bytes):
        return json.loads(value.decode("utf-8"))
    return value


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(out) or math.isinf(out):
        return default
    return out


def percentile_rank(reference: np.ndarray, value: float) -> float:
    if reference.size == 0:
        return 0.5
    return float(np.searchsorted(np.sort(reference), value, side="right") / reference.size)


def bucket_anomaly(score: float) -> str:
    if score < 0.01:
        return "b0_0_01"
    if score < 0.05:
        return "b1_01_05"
    if score < 0.10:
        return "b2_05_10"
    if score < 0.20:
        return "b3_10_20"
    if score < 0.40:
        return "b4_20_40"
    if score < 0.60:
        return "b5_40_60"
    if score < 0.80:
        return "b6_60_80"
    return "b7_80_100"


def bucket_confidence(score: float) -> str:
    if score < 0.25:
        return "c0_0_25"
    if score < 0.50:
        return "c1_25_50"
    if score < 0.70:
        return "c2_50_70"
    if score < 0.85:
        return "c3_70_85"
    if score < 0.95:
        return "c4_85_95"
    return "c5_95_100"


def bucket_delta_ms(delta_ms: float) -> str:
    if delta_ms < 1000:
        return "instant_0_1s"
    if delta_ms < 5000:
        return "short_1_5s"
    if delta_ms < 30000:
        return "normal_5_30s"
    if delta_ms < 300000:
        return "long_30s_5m"
    if delta_ms < 1800000:
        return "very_long_5m_30m"
    return "session_gap_30m_plus"


def classification_metrics(y_true: list[int], y_score: list[float]) -> dict[str, float]:
    y = np.asarray(y_true, dtype=int)
    scores = np.asarray(y_score, dtype=float)
    if len(np.unique(y)) < 2:
        return {
            "auc": float("nan"),
            "eer": float("nan"),
            "precision_at_1pct_fpr": float("nan"),
            "recall_at_1pct_fpr": float("nan"),
            "threshold_at_1pct_fpr": float("nan"),
        }
    auc = float(roc_auc_score(y, scores))
    fpr, tpr, thresholds = roc_curve(y, scores)
    fnr = 1.0 - tpr
    eer_idx = int(np.nanargmin(np.abs(fpr - fnr)))
    eer = float((fpr[eer_idx] + fnr[eer_idx]) / 2.0)
    finite = np.isfinite(thresholds)
    valid = np.where((fpr <= 0.01) & finite)[0]
    if valid.size == 0:
        finite_idx = np.where(finite)[0]
        idx = int(finite_idx[np.argmin(np.abs(fpr[finite_idx] - 0.01))]) if finite_idx.size else 0
    else:
        idx = int(valid[np.argmax(tpr[valid])])
    threshold = float(thresholds[idx])
    preds = scores >= threshold
    tp = int(((preds == 1) & (y == 1)).sum())
    fp = int(((preds == 1) & (y == 0)).sum())
    fn = int(((preds == 0) & (y == 1)).sum())
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    return {
        "auc": auc,
        "eer": eer,
        "precision_at_1pct_fpr": float(precision),
        "recall_at_1pct_fpr": float(recall),
        "threshold_at_1pct_fpr": threshold,
    }
