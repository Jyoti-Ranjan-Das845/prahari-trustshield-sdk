from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from .risk_common import OneHotTreeRiskModel, clamp, risk_band, safe_float


ACTION_FEATURES = [
    "channel",
    "action_type",
    "action_family",
    "severity_tier",
    "requires_mfa_flag",
    "amount",
    "amount_bucket",
    "amount_percentile_for_user",
    "amount_percentile_for_channel",
    "daily_limit_utilization_ratio",
    "beneficiary_age_minutes",
    "new_beneficiary_flag",
    "first_payment_to_beneficiary_flag",
    "beneficiary_risk_bucket",
    "same_bank_flag",
    "actions_last_5m",
    "transfers_last_1h",
    "amount_sum_last_24h",
    "failed_action_count_last_30m",
    "account_age_days",
    "recent_password_reset_flag",
    "recent_device_change_flag",
    "recent_profile_change_flag",
    "upi_collect_flag",
    "qr_payment_flag",
    "mandate_flag",
    "card_not_present_flag",
]

ACTION_DYNAMIC_FEATURE_PREFIXES = ("dataset_feature__", "provider_feature__")

ACTION_SEVERITY: dict[str, tuple[str, float, str]] = {
    "login": ("low", 0.15, "access"),
    "upi_login": ("low", 0.15, "access"),
    "balance_view": ("low", 0.12, "view"),
    "dashboard_view": ("low", 0.10, "view"),
    "statement_view": ("medium", 0.35, "view"),
    "bill_payment": ("medium", 0.45, "payment"),
    "beneficiary_add": ("high", 0.72, "payee"),
    "beneficiary_modify": ("high", 0.70, "payee"),
    "fund_transfer": ("high", 0.72, "transfer"),
    "upi_transfer": ("critical", 0.82, "transfer"),
    "upi_collect_approve": ("critical", 0.80, "transfer"),
    "qr_payment": ("high", 0.68, "transfer"),
    "mandate_create": ("critical", 0.84, "mandate"),
    "mandate_approve": ("critical", 0.86, "mandate"),
    "limit_change": ("high", 0.74, "account_change"),
    "password_reset": ("critical", 0.90, "account_change"),
    "upi_pin_set": ("critical", 0.88, "account_change"),
    "upi_pin_reset": ("critical", 0.92, "account_change"),
    "profile_update": ("high", 0.62, "account_change"),
    "device_bind": ("critical", 0.80, "device_change"),
    "device_binding": ("critical", 0.80, "device_change"),
    "card_payment": ("high", 0.65, "card"),
    "card_limit_change": ("critical", 0.82, "card"),
    "card_tokenization": ("high", 0.72, "card"),
    "card_block_unblock": ("high", 0.70, "card"),
    "international_usage_toggle": ("critical", 0.86, "card"),
}


class ActionSeverityDetector:
    def __init__(self, seed: int = 20260630) -> None:
        self.seed = seed
        self.model = OneHotTreeRiskModel(seed=seed)
        self.feature_columns = list(ACTION_FEATURES)
        self.is_fitted = False

    def fit(self, rows: pd.DataFrame) -> "ActionSeverityDetector":
        frame = rows.copy()
        normalized = pd.DataFrame([normalize_action_request(row.to_dict()) for _, row in frame.iterrows()])
        normalized["label"] = frame["label"].astype(int).to_numpy()
        dynamic_features = dynamic_action_feature_columns(normalized)
        self.feature_columns = list(dict.fromkeys(ACTION_FEATURES + dynamic_features))
        self.model.fit(normalized[self.feature_columns + ["label"]], label_column="label")
        self.is_fitted = True
        return self

    def score(self, action: dict[str, Any]) -> dict[str, Any]:
        row = normalize_action_request(action)
        severity_tier = str(row["severity_tier"])
        severity_score = safe_float(row["action_severity_score"])
        features = getattr(self, "feature_columns", ACTION_FEATURES)
        fraud_score = self.model.predict_one({feature: row.get(feature, 0.0) for feature in features}) if self.is_fitted else 0.0
        module_score = clamp(max(severity_score, 0.60 * fraud_score + 0.40 * severity_score))
        reasons = action_reason_codes(row)
        return {
            "schema_version": "action.module_evidence.v1",
            "module": "action_severity",
            "channel": row["channel"],
            "action_type": row["action_type"],
            "severity_tier": severity_tier,
            "action_severity_score": severity_score,
            "action_fraud_score": fraud_score,
            "action_module_score": module_score,
            "risk_band": risk_band(module_score),
            "reason_codes": reasons or ["none"],
        }

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path, compress=3)
        return path

    @staticmethod
    def load(path: Path) -> "ActionSeverityDetector":
        return joblib.load(path)


def normalize_action_request(action: dict[str, Any]) -> dict[str, Any]:
    action_type = str(action.get("action_type", "unknown"))
    tier, base_score, family = ACTION_SEVERITY.get(action_type, ("medium", 0.40, "unknown"))
    amount = safe_float(action.get("amount"), 0.0)
    row = dict(action)
    row.setdefault("channel", "unknown")
    row["action_type"] = action_type
    row["action_family"] = str(action.get("action_family", family))
    row["severity_tier"] = str(action.get("severity_tier", tier))
    row["action_severity_score"] = safe_float(action.get("action_severity_score"), base_score)
    row["requires_mfa_flag"] = int(row["severity_tier"] in {"high", "critical"})
    row["amount"] = amount
    row["amount_bucket"] = amount_bucket(amount)
    row["amount_percentile_for_user"] = safe_float(action.get("amount_percentile_for_user"), min(amount / 50000.0, 1.0))
    row["amount_percentile_for_channel"] = safe_float(action.get("amount_percentile_for_channel"), min(amount / 100000.0, 1.0))
    row["daily_limit_utilization_ratio"] = safe_float(action.get("daily_limit_utilization_ratio"), min(amount / 100000.0, 1.0))
    for key in ACTION_FEATURES:
        row.setdefault(key, 0.0)
    return row


def dynamic_action_feature_columns(frame: pd.DataFrame) -> list[str]:
    return sorted(
        column
        for column in frame.columns.astype(str)
        if any(column.startswith(prefix) for prefix in ACTION_DYNAMIC_FEATURE_PREFIXES)
    )


def action_reason_codes(row: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    if str(row.get("severity_tier")) == "critical":
        reasons.append("critical_action")
    if safe_float(row.get("new_beneficiary_flag")) >= 0.5 and safe_float(row.get("first_payment_to_beneficiary_flag")) >= 0.5:
        reasons.append("first_payment_to_new_beneficiary")
    if safe_float(row.get("amount_percentile_for_user")) >= 0.95:
        reasons.append("amount_above_user_p95")
    if safe_float(row.get("daily_limit_utilization_ratio")) >= 0.80:
        reasons.append("high_daily_limit_utilization")
    if safe_float(row.get("recent_password_reset_flag")) >= 0.5:
        reasons.append("recent_password_reset")
    if safe_float(row.get("recent_device_change_flag")) >= 0.5:
        reasons.append("recent_device_change")
    if safe_float(row.get("failed_action_count_last_30m")) >= 3:
        reasons.append("recent_failed_actions")
    return reasons


def amount_bucket(amount: float) -> str:
    amount = float(amount)
    if amount <= 0:
        return "none"
    if amount < 500:
        return "small"
    if amount < 5000:
        return "medium"
    if amount < 25000:
        return "large"
    return "very_large"
