from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .risk_common import OneHotTreeRiskModel, clamp, risk_band, safe_float


ENVIRONMENT_FEATURES = [
    "ip_country",
    "ip_region",
    "asn",
    "asn_org",
    "is_datacenter_asn",
    "is_proxy",
    "is_vpn",
    "is_tor",
    "proxy_type",
    "ip_reputation_bucket",
    "geo_distance_from_home_km",
    "country_changed_flag",
    "impossible_travel_flag",
    "timezone_ip_mismatch",
    "locale_ip_mismatch",
    "device_age_days",
    "fingerprint_seen_count_30d",
    "new_device_flag",
    "cookie_missing_on_known_device",
    "user_agent_change_flag",
    "webdriver_flag",
    "headless_flag",
    "debugger_flag",
    "emulator_flag",
    "root_or_jailbreak_flag",
    "tampered_app_flag",
    "screen_resolution_bucket",
    "browser_feature_entropy_bucket",
    "hour_of_day",
    "day_of_week",
    "network_change_count_session",
    "app_version_age_days",
    "os_version_age_days",
]


@dataclass
class UserEnvironmentBaseline:
    countries: set[str] = field(default_factory=set)
    asns: set[str] = field(default_factory=set)
    devices: set[str] = field(default_factory=set)
    hours: list[float] = field(default_factory=list)

    def score(self, row: dict[str, Any]) -> tuple[float, list[str]]:
        score = 0.0
        reasons: list[str] = []
        country = str(row.get("ip_country", "unknown"))
        asn = str(row.get("asn", "unknown"))
        device = str(row.get("device_id_hash", row.get("fingerprint_hash", "unknown")))
        if self.countries and country not in self.countries:
            score += 0.35
            reasons.append("country_not_in_user_baseline")
        if self.asns and asn not in self.asns:
            score += 0.20
            reasons.append("asn_not_in_user_baseline")
        if self.devices and device not in self.devices:
            score += 0.30
            reasons.append("device_not_in_user_baseline")
        if self.hours:
            hour = safe_float(row.get("hour_of_day"), 12.0)
            median = float(np.median(np.asarray(self.hours, dtype=float)))
            if abs(hour - median) >= 8:
                score += 0.15
                reasons.append("login_hour_drift")
        return clamp(score), reasons


class EnvironmentDetector:
    def __init__(self, seed: int = 20260630) -> None:
        self.seed = seed
        self.model = OneHotTreeRiskModel(seed=seed)
        self.user_baselines: dict[str, UserEnvironmentBaseline] = {}
        self.is_fitted = False

    def fit(self, rows: pd.DataFrame) -> "EnvironmentDetector":
        frame = rows.copy()
        for feature in ENVIRONMENT_FEATURES:
            if feature not in frame.columns:
                frame[feature] = 0.0
        self.model.fit(frame[ENVIRONMENT_FEATURES + ["label"]], label_column="label")
        self.user_baselines = _fit_user_baselines(frame)
        self.is_fitted = True
        return self

    def score(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        row = _normalize_snapshot(snapshot)
        rule_score, rule_reasons = environment_rule_score(row)
        ml_probability = self.model.predict_one({feature: row.get(feature, 0.0) for feature in ENVIRONMENT_FEATURES}) if self.is_fitted else 0.0
        user_id = str(row.get("user_id", "unknown"))
        drift_score, drift_reasons = self.user_baselines.get(user_id, UserEnvironmentBaseline()).score(row)
        final = clamp(0.45 * rule_score + 0.35 * ml_probability + 0.20 * drift_score)
        reasons = list(dict.fromkeys(rule_reasons + drift_reasons))
        if not reasons:
            reasons = ["none"]
        confidence = clamp(0.55 + 0.15 * int(self.is_fitted) + 0.10 * int(bool(rule_reasons)) + 0.10 * int(user_id in self.user_baselines))
        return {
            "schema_version": "env.module_evidence.v1",
            "module": "environment",
            "environment_score": final,
            "confidence": confidence,
            "risk_band": risk_band(final),
            "feature_mask": {
                "ip_intelligence": any(str(row.get(key, "")) not in {"", "0", "unknown"} for key in ["ip_country", "asn", "is_proxy", "is_vpn", "is_tor"]),
                "device_fingerprint": any(str(row.get(key, "")) not in {"", "0", "unknown"} for key in ["device_id_hash", "fingerprint_hash", "new_device_flag"]),
                "browser_integrity": any(str(row.get(key, "")) not in {"", "0", "unknown"} for key in ["webdriver_flag", "headless_flag", "emulator_flag"]),
                "geo_consistency": any(str(row.get(key, "")) not in {"", "0", "unknown"} for key in ["geo_distance_from_home_km", "country_changed_flag", "timezone_ip_mismatch"]),
            },
            "rule_score": rule_score,
            "ml_risk_probability": ml_probability,
            "user_environment_drift_score": drift_score,
            "reason_codes": reasons,
        }

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path, compress=3)
        return path

    @staticmethod
    def load(path: Path) -> "EnvironmentDetector":
        return joblib.load(path)


def environment_rule_score(row: dict[str, Any]) -> tuple[float, list[str]]:
    score = 0.0
    reasons: list[str] = []
    if _flag(row, "is_tor"):
        score += 0.45
        reasons.append("tor_detected")
    if _flag(row, "is_proxy") or _flag(row, "is_vpn"):
        score += 0.35
        reasons.append("vpn_or_proxy_detected")
    if _flag(row, "is_datacenter_asn"):
        score += 0.15
        reasons.append("datacenter_asn")
    if _flag(row, "impossible_travel_flag") or safe_float(row.get("geo_distance_from_home_km")) >= 1200:
        score += 0.30
        reasons.append("impossible_or_large_geo_shift")
    if _flag(row, "new_device_flag"):
        score += 0.20
        reasons.append("new_device")
    if _flag(row, "timezone_ip_mismatch") or _flag(row, "locale_ip_mismatch"):
        score += 0.15
        reasons.append("timezone_or_locale_mismatch")
    if _flag(row, "webdriver_flag") or _flag(row, "headless_flag"):
        score += 0.35
        reasons.append("headless_or_automation_detected")
    if _flag(row, "emulator_flag") or _flag(row, "root_or_jailbreak_flag") or _flag(row, "tampered_app_flag"):
        score += 0.30
        reasons.append("device_integrity_risk")
    if safe_float(row.get("network_change_count_session")) >= 3:
        score += 0.10
        reasons.append("unstable_network_session")
    return clamp(score), reasons


def _fit_user_baselines(frame: pd.DataFrame) -> dict[str, UserEnvironmentBaseline]:
    baselines: dict[str, UserEnvironmentBaseline] = {}
    normal = frame[frame["label"].astype(int) == 0].copy() if "label" in frame.columns else frame.copy()
    for user_id, group in normal.groupby("user_id"):
        baselines[str(user_id)] = UserEnvironmentBaseline(
            countries=set(group.get("ip_country", pd.Series(dtype=str)).astype(str)),
            asns=set(group.get("asn", pd.Series(dtype=str)).astype(str)),
            devices=set(group.get("device_id_hash", pd.Series(dtype=str)).astype(str)),
            hours=[safe_float(value) for value in group.get("hour_of_day", pd.Series(dtype=float)).tolist()],
        )
    return baselines


def _flag(row: dict[str, Any], key: str) -> bool:
    return safe_float(row.get(key), 0.0) >= 0.5


def _normalize_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    row = dict(snapshot)
    if "environment_score" in row and "is_proxy" not in row:
        row["prior_environment_score"] = row["environment_score"]
    for feature in ENVIRONMENT_FEATURES:
        row.setdefault(feature, 0.0)
    row.setdefault("user_id", "unknown")
    return row
