from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from .schema import BEHAVIOR_FAMILIES as SCHEMA_BEHAVIOR_FAMILIES


BEHAVIOR_FAMILIES: tuple[str, ...] = tuple(SCHEMA_BEHAVIOR_FAMILIES)
DECISIONS: tuple[str, ...] = ("ALLOW", "MONITOR", "STEP_UP", "BLOCK_OR_HOLD")
DecisionName = Literal["ALLOW", "MONITOR", "STEP_UP", "BLOCK_OR_HOLD"]


class SegmentRequest(BaseModel):
    source_dataset: str = "live_demo"
    source_user_id: str = "demo_user_000"
    source_session_id: str = "live_session"
    segment_id: str
    behavior_family: str
    segment_start_ms: float = 0
    segment_end_ms: float = 1
    duration_ms: float = 1
    surface_channel: str = "desktop_web"
    input_method: str = "keyboard_mouse"
    flow_family: str = "generic_form"
    semantic_family: str = "generic_text"
    banking_channel: str = "internet_banking"
    feature_vector: dict[str, Any] = Field(default_factory=dict)
    label_type: str = "unknown"
    source_split: str = "live"


class SegmentBatchRequest(BaseModel):
    segments: list[SegmentRequest]


class TokenBatchRequest(BaseModel):
    tokens: list[dict[str, Any]]


class JourneyRequest(BaseModel):
    events: list[dict[str, Any]] = Field(default_factory=list)


class FinalRiskRequest(BaseModel):
    human_behavior: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)
    journey: JourneyRequest = Field(default_factory=JourneyRequest)
    action: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    ok: bool
    family_artifact: bool
    stream_artifact: bool
    environment_artifact: bool
    journey_artifact: bool
    action_artifact: bool
