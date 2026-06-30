from __future__ import annotations

from typing import Any

import pandas as pd

from .contracts import FinalRiskRequest, SegmentBatchRequest, SegmentRequest, TokenBatchRequest
from .schema import context_key
from .stream_model import build_behavior_streams
from .utils import json_dumps


class PrahariScoringService:
    """Application service for PRAHARI scoring.

    The service owns orchestration only. Browser collection, HTTP transport,
    model persistence, and UI enforcement stay outside this layer.
    """

    def __init__(
        self,
        *,
        family_registry: Any | None = None,
        stream_detector: Any | None = None,
        environment_detector: Any | None = None,
        journey_detector: Any | None = None,
        action_detector: Any | None = None,
        final_decision_engine: Any | None = None,
    ) -> None:
        self.family_registry = family_registry
        self.stream_detector = stream_detector
        self.environment_detector = environment_detector
        self.journey_detector = journey_detector
        self.action_detector = action_detector
        self.final_decision_engine = final_decision_engine

    def score_segments(self, batch: SegmentBatchRequest) -> dict[str, Any]:
        if not batch.segments:
            return {"family_evidence": [], "stream": None}
        registry = self._required(self.family_registry, "family_registry")
        detector = self._required(self.stream_detector, "stream_detector")
        frame = pd.DataFrame([segment_to_row(segment) for segment in batch.segments])
        evidence = normalize_family_evidence(registry.score_dataframe(frame))
        streams = build_behavior_streams(evidence)
        stream_score = None
        if not streams.empty:
            stream_score = detector.score_streams(streams).iloc[0].to_dict()
        return {
            "family_evidence": evidence.to_dict(orient="records"),
            "stream": stream_score,
        }

    def score_segment(self, segment: SegmentRequest) -> dict[str, Any]:
        registry = self._required(self.family_registry, "family_registry")
        row = segment_to_row(segment)
        score = registry.score_row(row)
        return {"context_key": context_key(row), **score}

    def score_tokens(self, batch: TokenBatchRequest) -> dict[str, Any]:
        detector = self._required(self.stream_detector, "stream_detector")
        return detector.score_tokens(batch.tokens)

    def score_final_risk(self, request: FinalRiskRequest) -> dict[str, Any]:
        environment = self._required(self.environment_detector, "environment_detector").score(request.environment)
        journey = self._required(self.journey_detector, "journey_detector").score(request.journey.events)
        action = self._required(self.action_detector, "action_detector").score(request.action)
        decision = self._required(self.final_decision_engine, "final_decision_engine").decide(
            human_behavior=request.human_behavior,
            environment=environment,
            journey=journey,
            action=action,
        )
        return {
            "human_behavior": request.human_behavior,
            "environment": environment,
            "journey": journey,
            "action": action,
            "decision": decision,
        }

    @staticmethod
    def _required(port: Any | None, name: str) -> Any:
        if port is None:
            raise RuntimeError(f"PRAHARI scoring service missing required port: {name}")
        return port


def segment_to_row(segment: SegmentRequest) -> dict[str, Any]:
    data = segment.model_dump()
    features = data.pop("feature_vector")
    data["feature_vector_json"] = json_dumps(features)
    data["feature_vector_version"] = "hb.features.v1"
    data["sample_size"] = int(features.get("key_count", features.get("point_count", features.get("touch_point_count", 1))))
    data["segment_quality"] = "live"
    return data


def normalize_family_evidence(evidence: pd.DataFrame) -> pd.DataFrame:
    frame = evidence.copy()
    defaults: dict[str, Any] = {
        "source_dataset": "live_demo",
        "source_user_id": "demo_user_000",
        "source_session_id": "live_session",
        "surface_channel": "desktop_web",
        "input_method": "keyboard_mouse",
        "flow_family": "generic_form",
        "semantic_family": "generic_text",
        "segment_start_ms": 0.0,
        "segment_end_ms": 1.0,
        "label_type": "unknown",
        "source_split": "live",
        "reason_codes": json_dumps(["none"]),
    }
    for column, value in defaults.items():
        if column not in frame.columns:
            frame[column] = value
    frame["reason_codes"] = frame["reason_codes"].map(lambda value: json_dumps(value) if isinstance(value, list) else value)
    return frame
