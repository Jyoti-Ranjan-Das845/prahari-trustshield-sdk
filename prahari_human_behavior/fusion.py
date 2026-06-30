from __future__ import annotations

from typing import Any

from .risk_common import clamp, risk_band, safe_float


class FinalRiskDecisionEngine:
    def __init__(
        self,
        human_weight: float = 0.30,
        environment_weight: float = 0.25,
        journey_weight: float = 0.25,
        action_weight: float = 0.20,
    ) -> None:
        self.human_weight = human_weight
        self.environment_weight = environment_weight
        self.journey_weight = journey_weight
        self.action_weight = action_weight

    def decide(
        self,
        *,
        human_behavior: dict[str, Any],
        environment: dict[str, Any],
        journey: dict[str, Any],
        action: dict[str, Any],
    ) -> dict[str, Any]:
        human_score = safe_float(human_behavior.get("human_behavior_score", human_behavior.get("final_human_risk_score", human_behavior.get("module_score", 0.0))))
        environment_score = safe_float(environment.get("environment_score"))
        journey_score = safe_float(journey.get("journey_score"))
        action_score = safe_float(action.get("action_module_score", action.get("action_severity_score", 0.0)))
        action_reasons = set(action.get("reason_codes", []))
        environment_reasons = set(environment.get("reason_codes", []))
        severity_tier = str(action.get("severity_tier", "")).lower()
        sensitive_action = severity_tier in {"high", "critical"} or action_score >= 0.70
        high_value_action = bool({"amount_above_user_p95", "high_daily_limit_utilization"} & action_reasons)
        risky_environment_signal = bool({"vpn_or_proxy_detected", "tor_detected", "new_device", "device_not_in_user_baseline"} & environment_reasons)
        weighted = clamp(
            self.human_weight * human_score
            + self.environment_weight * environment_score
            + self.journey_weight * journey_score
            + self.action_weight * action_score
        )
        boost, reasons = self._interaction_boosts(human_score, environment, journey, action)
        final = clamp(weighted + boost)
        if sensitive_action and human_score >= 0.70 and environment_score >= 0.65:
            decision = "BLOCK_OR_HOLD"
            reasons.append("human_environment_anomaly_on_sensitive_action")
        elif action_score >= 0.85 and max(environment_score, journey_score, human_score) >= 0.65:
            decision = "BLOCK_OR_HOLD"
        elif high_value_action and action_score >= 0.70:
            decision = "STEP_UP"
            reasons.append("high_value_action_requires_step_up")
        elif action_score >= 0.70 and final >= 0.60:
            decision = "STEP_UP"
        elif final >= 0.75:
            decision = "STEP_UP"
        elif environment_score >= 0.65:
            decision = "MONITOR"
        elif environment_score >= 0.60 and risky_environment_signal:
            decision = "MONITOR"
            reasons.append("borderline_risky_environment")
        elif final >= 0.45:
            decision = "MONITOR"
        else:
            decision = "ALLOW"
        return {
            "schema_version": "prahari.final_decision.v1",
            "module": "final_decision",
            "weighted_risk_score": weighted,
            "interaction_boost": boost,
            "final_risk_score": final,
            "risk_band": risk_band(final),
            "decision": decision,
            "component_scores": {
                "human_behavior_score": human_score,
                "environment_score": environment_score,
                "journey_score": journey_score,
                "action_module_score": action_score,
            },
            "reason_codes": reasons or ["none"],
        }

    def _interaction_boosts(
        self,
        human_score: float,
        environment: dict[str, Any],
        journey: dict[str, Any],
        action: dict[str, Any],
    ) -> tuple[float, list[str]]:
        boost = 0.0
        reasons: list[str] = []
        env_reasons = set(environment.get("reason_codes", []))
        journey_reasons = set(journey.get("reason_codes", []))
        action_reasons = set(action.get("reason_codes", []))
        critical = str(action.get("severity_tier", "")).lower() == "critical" or safe_float(action.get("action_module_score")) >= 0.85
        if critical and ("new_device" in env_reasons or "device_not_in_user_baseline" in env_reasons):
            boost += 0.10
            reasons.append("new_device_plus_critical_action")
        if critical and ("vpn_or_proxy_detected" in env_reasons or "tor_detected" in env_reasons):
            boost += 0.15
            reasons.append("proxy_plus_critical_action")
        if critical and ("multiple_failed_login_attempts" in journey_reasons or "multiple_otp_failures" in journey_reasons):
            boost += 0.12
            reasons.append("auth_retries_plus_critical_action")
        if human_score >= 0.75 and "first_payment_to_new_beneficiary" in action_reasons:
            boost += 0.15
            reasons.append("human_anomaly_plus_new_beneficiary_transfer")
        if safe_float(journey.get("journey_score")) >= 0.60 and "first_payment_to_new_beneficiary" in action_reasons:
            boost += 0.15
            reasons.append("journey_anomaly_plus_new_beneficiary_transfer")
        if (
            human_score >= 0.60
            and safe_float(journey.get("journey_score")) >= 0.55
            and (critical or safe_float(action.get("action_module_score")) >= 0.70)
        ):
            boost += 0.12
            reasons.append("human_plus_journey_anomaly_on_sensitive_action")
        return clamp(boost), reasons
