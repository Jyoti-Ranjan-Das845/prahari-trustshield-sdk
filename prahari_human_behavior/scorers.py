from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from .schema import FEATURE_SCHEMA, context_key
from .utils import bucket_anomaly, bucket_confidence, json_dumps, json_loads, percentile_rank, safe_float


@dataclass
class BaselineModel:
    behavior_family: str
    context: str
    user_id: str | None
    feature_names: list[str]
    median: np.ndarray
    mad: np.ndarray
    train_mahal: np.ndarray
    train_max_z: np.ndarray
    train_mean_z: np.ndarray
    inv_cov: np.ndarray | None
    n_samples: int

    def _percentile_rank(self, reference_name: str, reference: np.ndarray, value: float) -> float:
        cache_name = f"_{reference_name}_sorted"
        sorted_reference = getattr(self, cache_name, None)
        if sorted_reference is None:
            sorted_reference = np.sort(reference)
            setattr(self, cache_name, sorted_reference)
        if sorted_reference.size == 0:
            return 0.0
        return float(np.searchsorted(sorted_reference, value, side="right") / sorted_reference.size)

    def _vector(self, feature_dict: dict[str, Any]) -> np.ndarray:
        values = [safe_float(feature_dict.get(name, np.nan), np.nan) for name in self.feature_names]
        x = np.asarray(values, dtype=float)
        missing = ~np.isfinite(x)
        if missing.any():
            x[missing] = self.median[missing]
        return x

    def raw_distances(self, feature_dict: dict[str, Any]) -> tuple[float, float, float]:
        x = self._vector(feature_dict)
        z = np.abs((x - self.median) / self.mad)
        max_z = float(np.max(z)) if z.size else 0.0
        mean_z = float(np.mean(z)) if z.size else 0.0
        if self.inv_cov is None:
            mahal = mean_z
        else:
            centered = (x - self.median).reshape(1, -1)
            mahal = float(np.sqrt(np.maximum(centered @ self.inv_cov @ centered.T, 0.0))[0][0])
        return mahal, max_z, mean_z

    def score(self, feature_dict: dict[str, Any]) -> dict[str, Any]:
        mahal, max_z, mean_z = self.raw_distances(feature_dict)
        rule_score, rules = family_rule_score(self.behavior_family, feature_dict)
        if self.inv_cov is None:
            family_distance = (
                0.65 * self._percentile_rank("train_max_z", self.train_max_z, max_z)
                + 0.25 * self._percentile_rank("train_mean_z", self.train_mean_z, mean_z)
                + 0.10 * rule_score
            )
        else:
            family_distance = (
                0.60 * self._percentile_rank("train_mahal", self.train_mahal, mahal)
                + 0.30 * self._percentile_rank("train_max_z", self.train_max_z, max_z)
                + 0.10 * rule_score
            )
        anomaly_score = float(np.clip(family_distance, 0.0, 1.0))
        reasons = list(rules)
        if anomaly_score >= 0.70 and "high_family_distance" not in reasons:
            reasons.append("high_family_distance")
        confidence = float(np.clip(np.sqrt(self.n_samples) / np.sqrt(30.0), 0.15, 0.99))
        return {
            "anomaly_score": anomaly_score,
            "confidence": confidence,
            "reason_codes": reasons or ["none"],
            "baseline_level": "user" if self.user_id else "population",
            "model_context": self.context,
            "model_sample_count": self.n_samples,
            "raw_mahalanobis": mahal,
            "raw_max_z": max_z,
            "raw_mean_z": mean_z,
        }


def fit_baseline(
    behavior_family: str,
    context: str,
    rows: pd.DataFrame,
    user_id: str | None = None,
    min_feature_coverage: float = 0.65,
) -> BaselineModel | None:
    feature_names = FEATURE_SCHEMA[behavior_family]
    feature_dicts = [json_loads(v) for v in rows["feature_vector_json"].tolist()]
    matrix = []
    for fd in feature_dicts:
        matrix.append([safe_float(fd.get(name, np.nan), np.nan) for name in feature_names])
    x = np.asarray(matrix, dtype=float)
    if x.ndim != 2 or x.shape[0] < 3:
        return None
    finite = np.isfinite(x)
    coverage = finite.mean(axis=0)
    variances = np.nanvar(x, axis=0)
    keep = (coverage >= min_feature_coverage) & (variances > 1e-12)
    if keep.sum() < 2:
        keep = coverage >= min_feature_coverage
    if keep.sum() < 2:
        return None
    x = x[:, keep]
    selected_names = [name for name, is_kept in zip(feature_names, keep) if bool(is_kept)]
    med = np.nanmedian(x, axis=0)
    inds = np.where(~np.isfinite(x))
    if inds[0].size:
        x[inds] = np.take(med, inds[1])
    mad = np.nanmedian(np.abs(x - med), axis=0)
    mad = np.where(mad < 1e-6, np.nanstd(x, axis=0), mad)
    mad = np.where(mad < 1e-6, 1.0, mad)
    z = (x - med) / mad
    max_z = np.max(np.abs(z), axis=1)
    mean_z = np.mean(np.abs(z), axis=1)
    inv_cov: np.ndarray | None = None
    train_mahal = mean_z.copy()
    if x.shape[0] >= max(12, x.shape[1] + 3):
        try:
            cov = LedoitWolf().fit(z)
            inv_cov = np.linalg.pinv(cov.covariance_)
            train_mahal = np.sqrt(np.maximum(np.sum((z @ inv_cov) * z, axis=1), 0.0))
        except Exception:
            inv_cov = None
            train_mahal = mean_z.copy()
    return BaselineModel(
        behavior_family=behavior_family,
        context=context,
        user_id=user_id,
        feature_names=selected_names,
        median=med,
        mad=mad,
        train_mahal=train_mahal.astype(float),
        train_max_z=max_z.astype(float),
        train_mean_z=mean_z.astype(float),
        inv_cov=inv_cov,
        n_samples=int(x.shape[0]),
    )


class FamilyScorerRegistry:
    def __init__(self, min_user_samples: int = 8, contrastive_families: tuple[str, ...] = ()) -> None:
        self.min_user_samples = min_user_samples
        self.contrastive_families = contrastive_families
        self.population_models: dict[tuple[str, str], BaselineModel] = {}
        self.user_models: dict[tuple[str, str, str], BaselineModel] = {}
        self.identity_models: dict[str, Pipeline] = {}
        self.identity_feature_names: dict[str, list[str]] = {}

    def fit(self, segments: pd.DataFrame) -> "FamilyScorerRegistry":
        train = segments[(segments["label_type"] == "normal") & (segments["source_split"] == "train")].copy()
        train["_context"] = train.apply(lambda row: context_key(row.to_dict()), axis=1)

        for family, fam_rows in train.groupby("behavior_family"):
            fallback = fit_baseline(family, "*", fam_rows)
            if fallback is not None:
                self.population_models[(family, "*")] = fallback
            for ctx, ctx_rows in fam_rows.groupby("_context"):
                model = fit_baseline(family, ctx, ctx_rows)
                if model is not None:
                    self.population_models[(family, ctx)] = model
            for (uid, ctx), user_ctx_rows in fam_rows.groupby(["source_user_id", "_context"]):
                if len(user_ctx_rows) < self.min_user_samples:
                    continue
                model = fit_baseline(family, ctx, user_ctx_rows, user_id=str(uid), min_feature_coverage=0.55)
                if model is not None:
                    self.user_models[(str(uid), family, ctx)] = model
            for uid, user_rows in fam_rows.groupby("source_user_id"):
                if len(user_rows) < self.min_user_samples:
                    continue
                model = fit_baseline(family, "*", user_rows, user_id=str(uid), min_feature_coverage=0.55)
                if model is not None:
                    self.user_models[(str(uid), family, "*")] = model
            if family in self.contrastive_families:
                identity_model = fit_identity_model(family, fam_rows)
                if identity_model is not None:
                    model, names = identity_model
                    self.identity_models[family] = model
                    self.identity_feature_names[family] = names
        return self

    def _select_model(self, user_id: str, family: str, ctx: str) -> BaselineModel | None:
        return (
            self.user_models.get((user_id, family, ctx))
            or self.user_models.get((user_id, family, "*"))
            or self.population_models.get((family, ctx))
            or self.population_models.get((family, "*"))
        )

    def score_row(self, row: pd.Series | dict, claimed_user_id: str | None = None) -> dict[str, Any]:
        if isinstance(row, pd.Series):
            row_dict = row.to_dict()
        else:
            row_dict = dict(row)
        family = str(row_dict["behavior_family"])
        user_id = str(claimed_user_id or row_dict.get("source_user_id", "unknown"))
        ctx = context_key(row_dict)
        model = self._select_model(user_id, family, ctx)
        started = perf_counter()
        if model is None:
            score = {
                "anomaly_score": 0.5,
                "confidence": 0.05,
                "reason_codes": ["no_baseline"],
                "baseline_level": "none",
                "model_context": "none",
                "model_sample_count": 0,
                "raw_mahalanobis": 0.0,
                "raw_max_z": 0.0,
                "raw_mean_z": 0.0,
            }
        else:
            score = model.score(json_loads(row_dict["feature_vector_json"]))
        identity_score = self._identity_score(family, user_id, json_loads(row_dict["feature_vector_json"]))
        if identity_score is not None:
            score["one_class_anomaly_score"] = score["anomaly_score"]
            score["identity_contrastive_anomaly_score"] = identity_score
            score["anomaly_score"] = float(np.clip(0.35 * score["anomaly_score"] + 0.65 * identity_score, 0.0, 1.0))
            if identity_score >= 0.80 and "identity_contrastive_mismatch" not in score["reason_codes"]:
                score["reason_codes"].append("identity_contrastive_mismatch")
        score["latency_ms"] = (perf_counter() - started) * 1000.0
        return score

    def _identity_score(self, family: str, claimed_user_id: str, feature_dict: dict[str, Any]) -> float | None:
        model = self.identity_models.get(family)
        if model is None:
            return None
        names = self.identity_feature_names[family]
        classes = list(model.named_steps["classifier"].classes_)
        if claimed_user_id not in classes:
            return None
        x = np.asarray([[safe_float(feature_dict.get(name, np.nan), np.nan) for name in names]], dtype=float)
        probs = model.predict_proba(x)[0]
        return float(1.0 - probs[classes.index(claimed_user_id)])

    def score_dataframe(self, segments: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for _, row in segments.iterrows():
            score = self.score_row(row)
            rows.append(
                {
                    "source_dataset": row["source_dataset"],
                    "source_user_id": row["source_user_id"],
                    "source_session_id": row["source_session_id"],
                    "segment_id": row["segment_id"],
                    "behavior_family": row["behavior_family"],
                    "context_key": context_key(row.to_dict()),
                    "surface_channel": row["surface_channel"],
                    "input_method": row["input_method"],
                    "flow_family": row["flow_family"],
                    "semantic_family": row["semantic_family"],
                    "segment_start_ms": float(row["segment_start_ms"]),
                    "segment_end_ms": float(row["segment_end_ms"]),
                    "anomaly_score": score["anomaly_score"],
                    "anomaly_score_bucket": bucket_anomaly(score["anomaly_score"]),
                    "confidence": score["confidence"],
                    "confidence_bucket": bucket_confidence(score["confidence"]),
                    "reason_codes": json_dumps(score["reason_codes"]),
                    "baseline_level": score["baseline_level"],
                    "label_type": row["label_type"],
                    "source_split": row["source_split"],
                    "scoring_latency_ms": score["latency_ms"],
                }
            )
        return pd.DataFrame(rows)

    def save(self, artifacts_dir: Path) -> None:
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, artifacts_dir / "family_registry.pkl")
        for family in FEATURE_SCHEMA:
            subset = FamilyScorerRegistry(min_user_samples=self.min_user_samples, contrastive_families=self.contrastive_families)
            subset.population_models = {k: v for k, v in self.population_models.items() if k[0] == family}
            subset.user_models = {k: v for k, v in self.user_models.items() if k[1] == family}
            subset.identity_models = {k: v for k, v in self.identity_models.items() if k == family}
            subset.identity_feature_names = {k: v for k, v in self.identity_feature_names.items() if k == family}
            joblib.dump(subset, artifacts_dir / f"{family}.pkl")

    @staticmethod
    def load(path: Path) -> "FamilyScorerRegistry":
        return joblib.load(path)


def family_rule_score(family: str, features: dict[str, Any]) -> tuple[float, list[str]]:
    rules: list[str] = []
    score = 0.0
    if family == "typing_rhythm":
        speed = safe_float(features.get("typing_speed_keys_per_sec"))
        if speed > 10.0 or speed < 0.4:
            rules.append("extreme_typing_speed")
            score = max(score, 0.9)
        if safe_float(features.get("std_flight_ms")) < 2.0 and safe_float(features.get("key_count")) >= 8:
            rules.append("constant_key_interval")
            score = max(score, 0.8)
        if safe_float(features.get("bulk_input_without_keydown_flag")) > 0:
            rules.append("large_bulk_input_without_keydown")
            score = max(score, 0.85)
    elif family == "pointer_movement":
        if safe_float(features.get("path_efficiency_ratio")) > 0.97 and safe_float(features.get("direction_change_count")) <= 1:
            rules.append("impossible_pointer_smoothness")
            score = max(score, 0.8)
        if safe_float(features.get("p95_velocity_norm_per_ms")) > 0.02:
            rules.append("teleporting_pointer")
            score = max(score, 0.9)
        if safe_float(features.get("click_hold_ms")) > 0 and safe_float(features.get("point_count")) < 3:
            rules.append("click_without_prior_pointer_context")
            score = max(score, 0.75)
    elif family == "touch_gesture":
        if safe_float(features.get("touch_p95_velocity")) > 0.03:
            rules.append("impossible_touch_velocity")
            score = max(score, 0.9)
        if safe_float(features.get("tap_duration_ms")) > 0 and safe_float(features.get("touch_point_count")) == 0:
            rules.append("tap_without_touchdown")
            score = max(score, 0.75)
        if safe_float(features.get("multi_touch_overlap_count")) > 2:
            rules.append("multi_touch_anomaly")
            score = max(score, 0.65)
    elif family == "scroll_behavior":
        if safe_float(features.get("scroll_to_click_delay_ms")) < 80 and safe_float(features.get("scroll_distance_y_norm")) > 0.5:
            rules.append("instant_scroll_to_submit")
            score = max(score, 0.85)
        if safe_float(features.get("p95_scroll_velocity")) > 0.02:
            rules.append("very_high_scroll_velocity")
            score = max(score, 0.8)
    elif family == "field_hesitation":
        if safe_float(features.get("focus_to_first_input_ms")) > 7000:
            rules.append("very_long_hesitation")
            score = max(score, 0.75)
        if safe_float(features.get("focus_to_first_input_ms")) < 35 and safe_float(features.get("last_input_to_submit_ms")) < 80:
            rules.append("zero_hesitation_high_sensitivity_action")
            score = max(score, 0.85)
    elif family == "paste_autofill":
        if safe_float(features.get("bulk_input_without_keydown_flag")) > 0:
            rules.append("bulk_input_without_keydown")
            score = max(score, 0.75)
        if safe_float(features.get("paste_after_focus_ms")) < 80 and safe_float(features.get("paste_event_count")) > 0:
            rules.append("instant_submit_after_bulk_input")
            score = max(score, 0.85)
        if safe_float(features.get("paste_field_count_in_session")) >= 3:
            rules.append("unusual_paste_context")
            score = max(score, 0.7)
    elif family == "correction_form_behavior":
        if safe_float(features.get("correction_rate")) > 0.35:
            rules.append("correction_rate_changed")
            score = max(score, 0.7)
        if safe_float(features.get("field_reorder_count")) > 2:
            rules.append("field_reorder_changed")
            score = max(score, 0.75)
        if safe_float(features.get("final_action_delay_ms")) < 100 and safe_float(features.get("delete_input_count")) > 0:
            rules.append("fast_submit_after_corrections")
            score = max(score, 0.8)
    elif family == "ui_navigation_flow":
        if safe_float(features.get("flow_duration_ms")) < 1000 and safe_float(features.get("flow_event_count")) > 20:
            rules.append("sensitive_fast_transition")
            score = max(score, 0.8)
        if safe_float(features.get("field_backtrack_count")) > 2 or safe_float(features.get("field_revisit_count")) > 4:
            rules.append("rare_transition")
            score = max(score, 0.65)
        if safe_float(features.get("pointer_path_efficiency_ratio")) > 0.97 and safe_float(features.get("pointer_direction_change_count")) <= 1:
            rules.append("impossible_pointer_smoothness")
            score = max(score, 0.75)
    return score, rules


def fit_identity_model(family: str, rows: pd.DataFrame) -> tuple[Pipeline, list[str]] | None:
    users = rows["source_user_id"].astype(str)
    if users.nunique() < 5 or len(rows) < 300:
        return None
    names = FEATURE_SCHEMA[family]
    matrix = []
    for raw in rows["feature_vector_json"].tolist():
        fd = json_loads(raw)
        matrix.append([safe_float(fd.get(name, np.nan), np.nan) for name in names])
    x = np.asarray(matrix, dtype=float)
    finite = np.isfinite(x)
    coverage = finite.mean(axis=0)
    variances = np.nanvar(x, axis=0)
    keep = (coverage >= 0.75) & (variances > 1e-12)
    if keep.sum() < 2:
        return None
    selected_names = [name for name, is_kept in zip(names, keep) if bool(is_kept)]
    model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                ExtraTreesClassifier(
                    n_estimators=400,
                    random_state=20260629,
                    min_samples_leaf=1,
                    class_weight="balanced",
                    n_jobs=1,
                ),
            ),
        ]
    )
    model.fit(x[:, keep], users.to_numpy())
    return model, selected_names
