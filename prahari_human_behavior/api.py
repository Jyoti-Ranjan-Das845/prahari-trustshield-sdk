from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .action_risk import ActionSeverityDetector
from .contracts import FinalRiskRequest, JourneyRequest, SegmentBatchRequest, SegmentRequest, TokenBatchRequest
from .environment import EnvironmentDetector
from .fusion import FinalRiskDecisionEngine
from .journey import JourneyDetector
from .scorers import FamilyScorerRegistry
from .service import PrahariScoringService
from .stream_model import StreamDetector


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"


SegmentPayload = SegmentRequest
SegmentBatch = SegmentBatchRequest
TokenBatch = TokenBatchRequest
JourneyPayload = JourneyRequest
FinalRiskPayload = FinalRiskRequest


app = FastAPI(title="PRAHARI Human Behavior Detector", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
_family_registry: FamilyScorerRegistry | None = None
_stream_detector: StreamDetector | None = None
_environment_detector: EnvironmentDetector | None = None
_journey_detector: JourneyDetector | None = None
_action_detector: ActionSeverityDetector | None = None
_final_decision_engine: FinalRiskDecisionEngine | None = None


def family_registry() -> FamilyScorerRegistry:
    global _family_registry
    if _family_registry is None:
        path = ARTIFACTS / "family_scorers" / "family_registry.pkl"
        if not path.exists():
            raise HTTPException(status_code=503, detail="Family scorer artifact missing. Run scripts/train_all.py first.")
        _family_registry = FamilyScorerRegistry.load(path)
    return _family_registry


def stream_detector() -> StreamDetector:
    global _stream_detector
    if _stream_detector is None:
        path = ARTIFACTS / "stream_model"
        if not (path / "stream_detector_meta.pkl").exists():
            raise HTTPException(status_code=503, detail="Stream detector artifact missing. Run scripts/train_all.py first.")
        _stream_detector = StreamDetector.load(path)
    return _stream_detector


def environment_detector() -> EnvironmentDetector:
    global _environment_detector
    if _environment_detector is None:
        path = ARTIFACTS / "remaining_modules" / "environment_detector.joblib"
        if not path.exists():
            raise HTTPException(status_code=503, detail="Environment detector artifact missing. Run scripts/train_remaining_modules.py first.")
        _environment_detector = EnvironmentDetector.load(path)
    return _environment_detector


def journey_detector() -> JourneyDetector:
    global _journey_detector
    if _journey_detector is None:
        path = ARTIFACTS / "remaining_modules" / "journey_detector.joblib"
        if not path.exists():
            raise HTTPException(status_code=503, detail="Journey detector artifact missing. Run scripts/train_remaining_modules.py first.")
        _journey_detector = JourneyDetector.load(path)
    return _journey_detector


def action_detector() -> ActionSeverityDetector:
    global _action_detector
    if _action_detector is None:
        path = ARTIFACTS / "remaining_modules" / "action_severity_detector.joblib"
        if not path.exists():
            raise HTTPException(status_code=503, detail="Action severity detector artifact missing. Run scripts/train_remaining_modules.py first.")
        _action_detector = ActionSeverityDetector.load(path)
    return _action_detector


def final_decision_engine() -> FinalRiskDecisionEngine:
    global _final_decision_engine
    if _final_decision_engine is None:
        _final_decision_engine = FinalRiskDecisionEngine()
    return _final_decision_engine


def human_behavior_service() -> PrahariScoringService:
    return PrahariScoringService(
        family_registry=family_registry(),
        stream_detector=stream_detector(),
    )


def final_risk_service() -> PrahariScoringService:
    return PrahariScoringService(
        environment_detector=environment_detector(),
        journey_detector=journey_detector(),
        action_detector=action_detector(),
        final_decision_engine=final_decision_engine(),
    )


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "family_artifact": (ARTIFACTS / "family_scorers" / "family_registry.pkl").exists(),
        "stream_artifact": (ARTIFACTS / "stream_model" / "stream_detector_meta.pkl").exists(),
        "environment_artifact": (ARTIFACTS / "remaining_modules" / "environment_detector.joblib").exists(),
        "journey_artifact": (ARTIFACTS / "remaining_modules" / "journey_detector.joblib").exists(),
        "action_artifact": (ARTIFACTS / "remaining_modules" / "action_severity_detector.joblib").exists(),
    }


@app.post("/score/segments")
def score_segments(batch: SegmentBatch) -> dict[str, Any]:
    return human_behavior_service().score_segments(batch)


@app.post("/score/tokens")
def score_tokens(batch: TokenBatch) -> dict[str, Any]:
    return human_behavior_service().score_tokens(batch)


@app.post("/score/final-risk")
def score_final_risk(payload: FinalRiskPayload) -> dict[str, Any]:
    return final_risk_service().score_final_risk(payload)


@app.post("/score/segment")
def score_segment(segment: SegmentPayload) -> dict[str, Any]:
    return human_behavior_service().score_segment(segment)
