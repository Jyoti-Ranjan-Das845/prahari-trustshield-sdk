from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return float(np.clip(float(value), low, high))


def risk_band(score: float) -> str:
    score = float(score)
    if score < 0.40:
        return "low"
    if score < 0.75:
        return "medium"
    return "high"


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if np.isfinite(out) else default


class DummyRiskModel:
    def __init__(self, probability: float = 0.0) -> None:
        self.probability = clamp(probability)

    def predict_proba(self, frame: pd.DataFrame) -> np.ndarray:
        n = len(frame)
        pos = np.full(n, self.probability, dtype=float)
        return np.column_stack([1.0 - pos, pos])


class OneHotTreeRiskModel:
    def __init__(self, n_estimators: int = 220, min_samples_leaf: int = 2, seed: int = 20260630) -> None:
        self.n_estimators = n_estimators
        self.min_samples_leaf = min_samples_leaf
        self.seed = seed
        self.model: ExtraTreesClassifier | DummyRiskModel = DummyRiskModel()
        self.columns: list[str] = []
        self.input_columns: list[str] = []

    def fit(self, rows: pd.DataFrame, label_column: str = "label") -> "OneHotTreeRiskModel":
        if label_column not in rows.columns:
            raise ValueError(f"Missing label column: {label_column}")
        self.input_columns = [column for column in rows.columns if column != label_column]
        x = self._encode(rows[self.input_columns], fit=True)
        y = rows[label_column].astype(int).to_numpy()
        if len(np.unique(y)) < 2:
            self.model = DummyRiskModel(float(np.mean(y)) if len(y) else 0.0)
            return self
        self.model = ExtraTreesClassifier(
            n_estimators=self.n_estimators,
            min_samples_leaf=self.min_samples_leaf,
            max_features="sqrt",
            class_weight="balanced",
            random_state=self.seed,
            n_jobs=-1,
        )
        self.model.fit(x, y)
        return self

    def predict_one(self, row: dict[str, Any]) -> float:
        frame = pd.DataFrame([row])
        return self.predict_frame(frame)[0]

    def predict_frame(self, rows: pd.DataFrame) -> list[float]:
        x = self._encode(rows.reindex(columns=self.input_columns, fill_value=0.0), fit=False)
        probabilities = self.model.predict_proba(x)[:, 1]
        return [clamp(float(value)) for value in probabilities]

    def _encode(self, rows: pd.DataFrame, *, fit: bool) -> pd.DataFrame:
        frame = rows.copy()
        for column in frame.columns:
            if frame[column].dtype == object:
                frame[column] = frame[column].fillna("unknown").astype(str)
            else:
                frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)
        encoded = pd.get_dummies(frame, dummy_na=False)
        if fit:
            self.columns = encoded.columns.astype(str).tolist()
            return encoded.reindex(columns=self.columns, fill_value=0.0)
        return encoded.reindex(columns=self.columns, fill_value=0.0)
