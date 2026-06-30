from __future__ import annotations

from typing import Any

import pandas as pd


def test_public_contract_names_are_stable() -> None:
    from prahari_human_behavior.contracts import (
        BEHAVIOR_FAMILIES,
        DECISIONS,
        FinalRiskRequest,
        SegmentBatchRequest,
        SegmentRequest,
    )

    assert BEHAVIOR_FAMILIES == (
        "typing_rhythm",
        "pointer_movement",
        "touch_gesture",
        "scroll_behavior",
        "field_hesitation",
        "paste_autofill",
        "correction_form_behavior",
        "ui_navigation_flow",
    )
    assert DECISIONS == ("ALLOW", "MONITOR", "STEP_UP", "BLOCK_OR_HOLD")

    segment = SegmentRequest(
        segment_id="s1_0_typing",
        behavior_family="typing_rhythm",
        feature_vector={"key_count": 8, "mean_dwell_ms": 90},
    )
    batch = SegmentBatchRequest(segments=[segment])
    assert batch.segments[0].source_dataset == "live_demo"
    assert batch.segments[0].banking_channel == "internet_banking"

    request = FinalRiskRequest(
        human_behavior={"human_behavior_score": 0.72},
        environment={"new_device_flag": 1},
        journey={"events": [{"event_type": "login_success", "timestamp_ms": 100}]},
        action={"channel": "upi", "action_type": "upi_transfer", "amount": 5000},
    )
    assert request.journey.events[0]["event_type"] == "login_success"


def test_scoring_service_uses_injected_ports_and_preserves_output_shape() -> None:
    from prahari_human_behavior.contracts import FinalRiskRequest, SegmentBatchRequest, SegmentRequest
    from prahari_human_behavior.service import PrahariScoringService

    service = PrahariScoringService(
        family_registry=FakeFamilyRegistry(),
        stream_detector=FakeStreamDetector(),
        environment_detector=FakeDetector({"schema_version": "env.module_evidence.v1", "environment_score": 0.20, "reason_codes": ["none"]}),
        journey_detector=FakeDetector({"schema_version": "journey.module_evidence.v1", "journey_score": 0.30, "reason_codes": ["none"]}),
        action_detector=FakeDetector({"schema_version": "action.module_evidence.v1", "action_module_score": 0.82, "severity_tier": "critical", "reason_codes": ["critical_action"]}),
        final_decision_engine=FakeDecisionEngine(),
    )

    segment_result = service.score_segments(
        SegmentBatchRequest(
            segments=[
                SegmentRequest(
                    source_user_id="u1",
                    source_session_id="sess1",
                    segment_id="seg1",
                    behavior_family="typing_rhythm",
                    feature_vector={"key_count": 8, "mean_dwell_ms": 90},
                )
            ]
        )
    )

    assert segment_result["family_evidence"][0]["behavior_family"] == "typing_rhythm"
    assert segment_result["stream"]["stream_risk"] == 0.64

    final_result = service.score_final_risk(
        FinalRiskRequest(
            human_behavior={"human_behavior_score": 0.64},
            environment={"new_device_flag": 1},
            journey={"events": [{"event_type": "login_success", "timestamp_ms": 100}]},
            action={"channel": "upi", "action_type": "upi_transfer", "amount": 5000},
        )
    )

    assert final_result["human_behavior"]["human_behavior_score"] == 0.64
    assert final_result["environment"]["environment_score"] == 0.20
    assert final_result["journey"]["journey_score"] == 0.30
    assert final_result["action"]["action_module_score"] == 0.82
    assert final_result["decision"]["decision"] == "STEP_UP"
    assert final_result["decision"]["final_risk_score"] == 0.82


class FakeFamilyRegistry:
    def score_dataframe(self, frame: pd.DataFrame) -> pd.DataFrame:
        row = frame.iloc[0].to_dict()
        return pd.DataFrame(
            [
                {
                    "source_dataset": row["source_dataset"],
                    "source_user_id": row["source_user_id"],
                    "source_session_id": row["source_session_id"],
                    "segment_id": row["segment_id"],
                    "behavior_family": row["behavior_family"],
                    "segment_start_ms": row["segment_start_ms"],
                    "segment_end_ms": row["segment_end_ms"],
                    "duration_ms": row["duration_ms"],
                    "flow_family": row["flow_family"],
                    "semantic_family": row["semantic_family"],
                    "anomaly_score": 0.42,
                    "anomaly_score_bucket": "b40_60",
                    "confidence": 0.80,
                    "confidence_bucket": "c80_100",
                    "reason_codes": ["none"],
                }
            ]
        )


class FakeStreamDetector:
    def score_streams(self, _streams: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame([{"source_session_id": "sess1", "stream_risk": 0.64, "reason_codes": ["medium_stream_risk"]}])


class FakeDetector:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response

    def score(self, _payload: Any) -> dict[str, Any]:
        return dict(self.response)


class FakeDecisionEngine:
    def decide(self, *, human_behavior: dict[str, Any], environment: dict[str, Any], journey: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
        score = max(
            human_behavior["human_behavior_score"],
            environment["environment_score"],
            journey["journey_score"],
            action["action_module_score"],
        )
        return {
            "schema_version": "prahari.final_decision.v1",
            "decision": "STEP_UP",
            "final_risk_score": score,
            "component_scores": {
                "human_behavior_score": human_behavior["human_behavior_score"],
                "environment_score": environment["environment_score"],
                "journey_score": journey["journey_score"],
                "action_module_score": action["action_module_score"],
            },
            "reason_codes": ["test"],
        }
