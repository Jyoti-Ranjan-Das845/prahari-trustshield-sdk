from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

import pandas as pd

from .action_risk import ActionSeverityDetector
from .environment import EnvironmentDetector
from .fusion import FinalRiskDecisionEngine
from .journey import JourneyDetector
from .risk_common import clamp, risk_band, safe_float
from .scorers import FamilyScorerRegistry
from .stream_model import StreamDetector, build_behavior_streams
from .utils import json_dumps


@dataclass(frozen=True)
class PrahariArtifactPaths:
    artifact_root: Path

    @property
    def family_registry(self) -> Path:
        return self.artifact_root / "family_scorers" / "family_registry.pkl"

    @property
    def stream_detector(self) -> Path:
        return self.artifact_root / "stream_model"

    @property
    def environment_detector(self) -> Path:
        return self.artifact_root / "remaining_modules" / "environment_detector.joblib"

    @property
    def journey_detector(self) -> Path:
        return self.artifact_root / "remaining_modules" / "journey_detector.joblib"

    @property
    def action_detector(self) -> Path:
        return self.artifact_root / "remaining_modules" / "action_severity_detector.joblib"


class PrahariRiskSystem:
    def __init__(
        self,
        *,
        environment_detector: EnvironmentDetector,
        journey_detector: JourneyDetector,
        action_detector: ActionSeverityDetector,
        final_decision_engine: FinalRiskDecisionEngine | None = None,
        family_registry: FamilyScorerRegistry | None = None,
        stream_detector: StreamDetector | None = None,
    ) -> None:
        self.family_registry = family_registry
        self.stream_detector = stream_detector
        self.environment_detector = environment_detector
        self.journey_detector = journey_detector
        self.action_detector = action_detector
        self.final_decision_engine = final_decision_engine or FinalRiskDecisionEngine()

    @classmethod
    def from_artifacts(cls, artifact_root: Path | str) -> "PrahariRiskSystem":
        paths = PrahariArtifactPaths(Path(artifact_root))
        missing = [
            str(path)
            for path in [paths.environment_detector, paths.journey_detector, paths.action_detector]
            if not path.exists()
        ]
        if missing:
            raise FileNotFoundError("Missing required PRAHARI detector artifacts: " + ", ".join(missing))

        family_registry = FamilyScorerRegistry.load(paths.family_registry) if paths.family_registry.exists() else None
        stream_detector = StreamDetector.load(paths.stream_detector) if (paths.stream_detector / "stream_detector_meta.pkl").exists() else None
        return cls(
            family_registry=family_registry,
            stream_detector=stream_detector,
            environment_detector=EnvironmentDetector.load(paths.environment_detector),
            journey_detector=JourneyDetector.load(paths.journey_detector),
            action_detector=ActionSeverityDetector.load(paths.action_detector),
            final_decision_engine=FinalRiskDecisionEngine(),
        )

    def score_session(self, session: dict[str, Any]) -> dict[str, Any]:
        started = perf_counter()
        session_id = str(session.get("session_id", "unknown_session"))
        channel = str(session.get("channel", session.get("banking_channel", "unknown")))

        human_evidence = self.score_human_behavior(session)
        environment_evidence = self.environment_detector.score(dict(session.get("environment", {})))
        journey_evidence = self.journey_detector.score(self._journey_payload(session.get("journey", session.get("journey_events", []))))
        action_evidence = self.action_detector.score(dict(session.get("action", {})))
        decision = self.final_decision_engine.decide(
            human_behavior=human_evidence,
            environment=environment_evidence,
            journey=journey_evidence,
            action=action_evidence,
        )

        latency_ms = (perf_counter() - started) * 1000.0
        return {
            "schema_version": "prahari.full_session_score.v1",
            "module": "prahari_risk_system",
            "session_id": session_id,
            "channel": channel,
            "scenario_type": session.get("scenario_type", "unknown"),
            "label": session.get("label"),
            "human_behavior": human_evidence,
            "environment": environment_evidence,
            "journey": journey_evidence,
            "action": action_evidence,
            "decision": decision,
            "module_scores": dict(decision.get("component_scores", {})),
            "latency_ms": latency_ms,
        }

    def score_human_behavior(self, session: dict[str, Any]) -> dict[str, Any]:
        if "human_behavior" in session and isinstance(session["human_behavior"], dict):
            return normalize_human_evidence(session["human_behavior"])

        if "human_tokens" in session and self.stream_detector is not None:
            stream = self.stream_detector.score_tokens(list(session["human_tokens"]))
            return normalize_human_evidence(
                {
                    "human_behavior_score": stream.get("stream_risk", 0.0),
                    "source": "stream_detector_tokens",
                    "stream": stream,
                    "reason_codes": stream.get("reason_codes", []),
                }
            )

        if "human_segments" in session and self.family_registry is not None:
            evidence = self._score_human_segments(session["human_segments"])
            return normalize_human_evidence(evidence)

        return normalize_human_evidence({"human_behavior_score": 0.0, "source": "missing_human_signal", "reason_codes": ["human_signal_missing"]})

    def _score_human_segments(self, segments: list[dict[str, Any]]) -> dict[str, Any]:
        rows: list[dict[str, Any]] = []
        for idx, segment in enumerate(segments):
            row = dict(segment)
            features = row.pop("feature_vector", None)
            if features is not None and "feature_vector_json" not in row:
                row["feature_vector_json"] = json_dumps(features)
            row.setdefault("segment_id", f"segment_{idx}")
            row.setdefault("source_dataset", "live")
            row.setdefault("source_user_id", row.get("claimed_user_id", "unknown_user"))
            row.setdefault("source_session_id", row.get("session_id", "live_session"))
            row.setdefault("source_split", "live")
            row.setdefault("label_type", "unknown")
            rows.append(row)
        evidence = self.family_registry.score_dataframe(pd.DataFrame(rows))
        if self.stream_detector is not None:
            streams = build_behavior_streams(evidence)
            if not streams.empty:
                scored = self.stream_detector.score_streams(streams)
                stream_row = scored.iloc[0].to_dict()
                return {
                    "human_behavior_score": stream_row.get("stream_risk", 0.0),
                    "source": "family_registry_plus_stream_detector",
                    "family_evidence_count": int(len(evidence)),
                    "stream": stream_row,
                    "reason_codes": stream_row.get("reason_codes", []),
                }
        return {
            "human_behavior_score": float(evidence["anomaly_score"].max()) if not evidence.empty else 0.0,
            "source": "family_registry_max_family_score",
            "family_evidence_count": int(len(evidence)),
            "reason_codes": ["family_score_aggregate"],
        }

    @staticmethod
    def _journey_payload(payload: Any) -> Any:
        if isinstance(payload, dict) and "events" in payload:
            return payload
        if isinstance(payload, dict) and "events_json" in payload:
            return payload
        if isinstance(payload, list):
            return payload
        return {"events": []}


def normalize_human_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    score = clamp(safe_float(evidence.get("human_behavior_score", evidence.get("stream_risk", evidence.get("module_score", 0.0)))))
    row = dict(evidence)
    row["schema_version"] = str(row.get("schema_version", "human_behavior.module_evidence.v1"))
    row["module"] = str(row.get("module", "human_behavior"))
    row["human_behavior_score"] = score
    row["risk_band"] = str(row.get("risk_band", risk_band(score)))
    reasons = row.get("reason_codes", ["none"])
    row["reason_codes"] = reasons if isinstance(reasons, list) else [str(reasons)]
    row.setdefault("source", "provided")
    return row
