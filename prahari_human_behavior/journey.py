from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from .risk_common import OneHotTreeRiskModel, clamp, risk_band, safe_float


JOURNEY_EVENTS = {
    "login_start",
    "credential_submit",
    "login_fail",
    "login_success",
    "logout",
    "otp_requested",
    "otp_submit",
    "otp_fail",
    "otp_success",
    "step_up_requested",
    "step_up_success",
    "step_up_fail",
    "dashboard_view",
    "account_view",
    "statement_view",
    "menu_open",
    "search",
    "back",
    "refresh",
    "error_page",
    "beneficiary_add_start",
    "beneficiary_add_submit",
    "beneficiary_add_success",
    "beneficiary_add_fail",
    "beneficiary_select",
    "transfer_start",
    "amount_entered",
    "transfer_review",
    "transfer_submit",
    "transfer_success",
    "transfer_fail",
    "password_reset_start",
    "password_reset_success",
    "device_bind_start",
    "device_bind_success",
    "limit_change_start",
    "limit_change_success",
    "upi_pin_reset_start",
    "upi_pin_reset_success",
}

SENSITIVE_EVENTS = {
    "beneficiary_add_submit",
    "beneficiary_add_success",
    "transfer_submit",
    "transfer_success",
    "password_reset_success",
    "device_bind_success",
    "limit_change_success",
    "upi_pin_reset_success",
}

JOURNEY_DYNAMIC_FEATURE_PREFIXES = ("journey_feature__", "dataset_feature__", "provider_feature__")


class JourneyMarkovTransitionModel:
    def __init__(self) -> None:
        self.transition_counts: dict[str, Counter[str]] = defaultdict(Counter)
        self.state_counts: Counter[str] = Counter()
        self.train_scores: np.ndarray = np.asarray([], dtype=float)

    def fit(self, sequences: list[list[str]]) -> "JourneyMarkovTransitionModel":
        raw_scores: list[float] = []
        for seq in sequences:
            for event in seq:
                self.state_counts[event] += 1
            for previous, current in zip(seq, seq[1:]):
                self.transition_counts[previous][current] += 1
        for seq in sequences:
            raw_scores.append(self.raw_score(seq))
        self.train_scores = np.asarray(raw_scores, dtype=float)
        return self

    def raw_score(self, sequence: list[str]) -> float:
        if len(sequence) < 2:
            return 0.0
        vocab = max(len(self.state_counts), 1)
        nlls: list[float] = []
        for previous, current in zip(sequence, sequence[1:]):
            total = max(sum(self.transition_counts.get(previous, Counter()).values()), 0)
            count = self.transition_counts.get(previous, Counter()).get(current, 0)
            probability = (count + 1.0) / (total + vocab)
            nlls.append(-math.log(probability))
        return float(np.mean(nlls)) if nlls else 0.0

    def score(self, sequence: list[str]) -> tuple[float, list[str]]:
        raw = self.raw_score(sequence)
        if self.train_scores.size:
            reference = np.sort(self.train_scores)
            score = float(np.searchsorted(reference, raw, side="right") / reference.size)
        else:
            score = clamp(raw / 8.0)
        rare = []
        for previous, current in zip(sequence, sequence[1:]):
            if self.transition_counts.get(previous, Counter()).get(current, 0) == 0:
                rare.append("rare_transition")
                break
        return clamp(score), rare


class JourneyUserBaselineModel:
    def __init__(self) -> None:
        self.feature_columns: list[str] = []
        self.selected_feature_columns: list[str] = []
        self.model: Pipeline | None = None
        self.classes: list[str] = []

    def fit(self, features: pd.DataFrame, claimed_users: pd.Series, labels: pd.Series) -> "JourneyUserBaselineModel":
        self.feature_columns = features.columns.astype(str).tolist()
        normal = features[labels.astype(int).to_numpy() == 0].copy()
        users = claimed_users[labels.astype(int).to_numpy() == 0].astype(str).to_numpy()
        if normal.empty or len(np.unique(users)) < 2:
            return self
        numeric = normal.reindex(columns=self.feature_columns, fill_value=0.0).apply(pd.to_numeric, errors="coerce").fillna(0.0)
        selector = ExtraTreesClassifier(
            n_estimators=400,
            max_features=None,
            min_samples_leaf=1,
            random_state=31,
            n_jobs=-1,
        )
        selector.fit(numeric.to_numpy(dtype=float), users)
        selected_indexes = np.argsort(selector.feature_importances_)[::-1][: min(20, len(self.feature_columns))]
        self.selected_feature_columns = [self.feature_columns[index] for index in selected_indexes]
        selected_numeric = numeric.reindex(columns=self.selected_feature_columns, fill_value=0.0)
        self.model = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "classifier",
                    ExtraTreesClassifier(
                        n_estimators=800,
                        max_features=None,
                        min_samples_leaf=1,
                        random_state=2026,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
        self.model.fit(selected_numeric.to_numpy(dtype=float), users)
        self.classes = [str(value) for value in self.model.named_steps["classifier"].classes_]
        return self

    def score(self, feature_row: dict[str, Any], claimed_user_id: str | None) -> tuple[float, list[str]]:
        if not claimed_user_id or self.model is None or claimed_user_id not in self.classes:
            return 0.0, []
        columns = self.selected_feature_columns or self.feature_columns
        frame = pd.DataFrame([feature_row]).reindex(columns=columns, fill_value=0.0)
        numeric = frame.apply(pd.to_numeric, errors="coerce").fillna(0.0)
        probabilities = self.model.predict_proba(numeric.to_numpy(dtype=float))[0]
        class_index = self.classes.index(str(claimed_user_id))
        score = clamp(1.0 - float(probabilities[class_index]))
        reasons = ["claimed_user_behavior_mismatch"] if score >= 0.75 else []
        return score, reasons


class JourneyDetector:
    def __init__(self, seed: int = 20260630) -> None:
        self.seed = seed
        self.markov = JourneyMarkovTransitionModel()
        self.model = OneHotTreeRiskModel(seed=seed)
        self.user_baseline = JourneyUserBaselineModel()
        self.feature_columns: list[str] = []
        self.dynamic_feature_columns: list[str] = []
        self.is_fitted = False

    def fit(self, rows: pd.DataFrame) -> "JourneyDetector":
        frame = rows.copy()
        frame["_events"] = frame["events_json"].map(_load_events)
        normal_sequences = [_event_types(events) for events in frame[frame["label"].astype(int) == 0]["_events"].tolist()]
        self.markov.fit(normal_sequences)
        self.dynamic_feature_columns = dynamic_journey_feature_columns(frame)
        features = pd.DataFrame(
            [
                self._feature_row(events, _dynamic_features_from_row(row))
                for events, row in zip(frame["_events"].tolist(), frame.to_dict(orient="records"))
            ]
        )
        self.feature_columns = features.columns.astype(str).tolist()
        features["label"] = frame["label"].astype(int).to_numpy()
        self.model.fit(features, label_column="label")
        if "claimed_user_id" in frame.columns:
            self.user_baseline.fit(
                features.drop(columns=["label"]),
                frame["claimed_user_id"].astype(str),
                frame["label"].astype(int),
            )
        self.is_fitted = True
        return self

    def score(self, events: list[dict[str, Any]] | str | dict[str, Any]) -> dict[str, Any]:
        loaded, claimed_user_id, extra_features = _parse_journey_input(events)
        sequence = _event_types(loaded)
        rule_score, rule_reasons = journey_rule_score(loaded)
        markov_score, markov_reasons = self.markov.score(sequence)
        feature_row = self._feature_row(loaded, extra_features)
        model_input = {feature: feature_row.get(feature, 0.0) for feature in getattr(self, "feature_columns", [])}
        ml_probability = self.model.predict_one(model_input) if self.is_fitted else 0.0
        claimed_user_score, claimed_user_reasons = self.user_baseline.score(feature_row, claimed_user_id)
        base_score = clamp(0.35 * rule_score + 0.30 * markov_score + 0.35 * ml_probability)
        final = clamp(max(base_score, 0.65 * claimed_user_score + 0.35 * ml_probability))
        reasons = list(dict.fromkeys(rule_reasons + markov_reasons + claimed_user_reasons))
        if not reasons:
            reasons = ["none"]
        return {
            "schema_version": "journey.module_evidence.v1",
            "module": "journey",
            "journey_score": final,
            "confidence": clamp(0.50 + 0.15 * int(self.is_fitted) + min(len(sequence), 20) / 60.0),
            "risk_band": risk_band(final),
            "journey_event_count": len(sequence),
            "current_state": sequence[-1] if sequence else "unknown_event",
            "rule_score": rule_score,
            "rare_transition_score": markov_score,
            "journey_ml_probability": ml_probability,
            "claimed_user_anomaly_score": claimed_user_score,
            "reason_codes": reasons,
        }

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path, compress=3)
        return path

    @staticmethod
    def load(path: Path) -> "JourneyDetector":
        return joblib.load(path)

    def _feature_row(self, events: list[dict[str, Any]], extra_features: dict[str, Any] | None = None) -> dict[str, float]:
        features = journey_features(events)
        features["rare_transition_score"], _ = self.markov.score(_event_types(events))
        for key, value in (extra_features or {}).items():
            features[key] = safe_float(value)
        return features


def journey_rule_score(events: list[dict[str, Any]]) -> tuple[float, list[str]]:
    sequence = _event_types(events)
    counts = Counter(sequence)
    score = 0.0
    reasons: list[str] = []
    login_success_index = _first_index(sequence, "login_success")
    for sensitive in ["transfer_submit", "transfer_success", "beneficiary_add_success", "upi_pin_reset_success"]:
        index = _first_index(sequence, sensitive)
        if index is not None and (login_success_index is None or index < login_success_index):
            score += 0.35
            reasons.append(f"{sensitive.split('_')[0]}_before_login_success" if sensitive.startswith("transfer") else "sensitive_action_before_login_success")
            break
    if counts["login_fail"] >= 3:
        score += 0.25
        reasons.append("multiple_failed_login_attempts")
    if counts["otp_fail"] >= 2:
        score += 0.20
        reasons.append("multiple_otp_failures")
    if "upi_pin_reset_success" in sequence and ("transfer_submit" in sequence or "transfer_success" in sequence):
        score += 0.25
        reasons.append("pin_reset_before_transfer")
    if "password_reset_success" in sequence and ("transfer_submit" in sequence or "transfer_success" in sequence):
        score += 0.25
        reasons.append("password_reset_before_transfer")
    if "beneficiary_add_success" in sequence and "transfer_submit" in sequence:
        score += 0.20
        reasons.append("new_beneficiary_before_transfer")
    if counts["error_page"] >= 2:
        score += 0.10
        reasons.append("repeated_error_pages")
    return clamp(score), reasons


def journey_features(events: list[dict[str, Any]]) -> dict[str, float]:
    sequence = _event_types(events)
    timestamps = [safe_float(event.get("timestamp_ms"), float(index * 1000)) for index, event in enumerate(events)]
    if not timestamps:
        timestamps = [0.0]
    gaps = np.diff(np.asarray(timestamps, dtype=float)) if len(timestamps) > 1 else np.asarray([0.0])
    counts = Counter(sequence)
    transitions = Counter(zip(sequence, sequence[1:]))
    entropy = 0.0
    if transitions:
        values = np.asarray(list(transitions.values()), dtype=float)
        probs = values / values.sum()
        entropy = float(-(probs * np.log2(probs + 1e-12)).sum())
    return {
        "event_count": float(len(sequence)),
        "unique_event_count": float(len(set(sequence))),
        "failed_login_count": float(counts["login_fail"]),
        "otp_fail_count": float(counts["otp_fail"]),
        "error_page_count": float(counts["error_page"]),
        "sensitive_action_count": float(sum(counts[event] for event in SENSITIVE_EVENTS)),
        "session_duration_ms": float(max(timestamps) - min(timestamps)),
        "time_to_login_success_ms": _time_to(sequence, timestamps, "login_success"),
        "time_to_first_sensitive_action_ms": _time_to_first_of(sequence, timestamps, SENSITIVE_EVENTS),
        "mean_inter_event_gap_ms": float(np.mean(gaps)) if gaps.size else 0.0,
        "max_idle_gap_ms": float(np.max(gaps)) if gaps.size else 0.0,
        "journey_length": float(len(sequence)),
        "transition_entropy": entropy,
        "repeated_event_run_max": float(_max_repeated_run(sequence)),
        "backtrack_count": float(counts["back"]),
        "new_beneficiary_before_transfer_flag": float("beneficiary_add_success" in sequence and "transfer_submit" in sequence),
        "profile_change_before_transfer_flag": float(("profile_update" in sequence or "device_bind_success" in sequence) and "transfer_submit" in sequence),
        "password_reset_before_transfer_flag": float("password_reset_success" in sequence and "transfer_submit" in sequence),
        "critical_action_after_failed_otp_flag": float(counts["otp_fail"] > 0 and any(event in sequence for event in SENSITIVE_EVENTS)),
        "login_retry_rate": float(counts["login_fail"] / max(counts["credential_submit"], 1)),
        "otp_retry_rate": float(counts["otp_fail"] / max(counts["otp_submit"], 1)),
        "form_retry_count": float(counts["transfer_fail"] + counts["beneficiary_add_fail"]),
        "failed_to_success_transition_count": float(sum(1 for a, b in zip(sequence, sequence[1:]) if a.endswith("_fail") and b.endswith("_success"))),
    }


def dynamic_journey_feature_columns(frame: pd.DataFrame) -> list[str]:
    return sorted(
        column
        for column in frame.columns.astype(str)
        if any(column.startswith(prefix) for prefix in JOURNEY_DYNAMIC_FEATURE_PREFIXES)
    )


def _dynamic_features_from_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in row.items()
        if any(str(key).startswith(prefix) for prefix in JOURNEY_DYNAMIC_FEATURE_PREFIXES)
    }


def _parse_journey_input(events: list[dict[str, Any]] | str | dict[str, Any]) -> tuple[list[dict[str, Any]], str | None, dict[str, Any]]:
    if isinstance(events, dict):
        raw_events = events.get("events", events.get("events_json", []))
        extra = dict(events.get("features", {}))
        extra.update(_dynamic_features_from_row(events))
        claimed_user_id = events.get("claimed_user_id")
        return _load_events(raw_events), str(claimed_user_id) if claimed_user_id is not None else None, extra
    return _load_events(events), None, {}


def _load_events(events: list[dict[str, Any]] | str) -> list[dict[str, Any]]:
    if isinstance(events, str):
        loaded = json.loads(events)
    else:
        loaded = events
    return [dict(event) for event in loaded]


def _event_types(events: list[dict[str, Any]]) -> list[str]:
    return [str(event.get("event_type", "unknown_event")) if str(event.get("event_type", "unknown_event")) in JOURNEY_EVENTS else "unknown_event" for event in events]


def _first_index(sequence: list[str], event: str) -> int | None:
    try:
        return sequence.index(event)
    except ValueError:
        return None


def _time_to(sequence: list[str], timestamps: list[float], event: str) -> float:
    index = _first_index(sequence, event)
    return float(timestamps[index] - timestamps[0]) if index is not None and timestamps else 0.0


def _time_to_first_of(sequence: list[str], timestamps: list[float], events: set[str]) -> float:
    indexes = [index for index, event in enumerate(sequence) if event in events]
    return float(timestamps[min(indexes)] - timestamps[0]) if indexes and timestamps else 0.0


def _max_repeated_run(sequence: list[str]) -> int:
    current = 0
    best = 0
    previous = None
    for event in sequence:
        current = current + 1 if event == previous else 1
        best = max(best, current)
        previous = event
    return best
